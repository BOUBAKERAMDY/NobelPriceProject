"""Prototype LLM : question en langage naturel -> SPARQL -> exécution dans Corese.

Usage :
  python scripts/llm_sparql.py                      # 3 questions x 4 configurations
  python scripts/llm_sparql.py --only q10           # une seule question
  python scripts/llm_sparql.py --ask "question..."  # question libre (config complète)
  python scripts/llm_sparql.py --prepare            # mode manuel, sans clé : écrit les prompts
  python scripts/llm_sparql.py --evaluate           # mode manuel : évalue les réponses collées

Configurations comparées :
  zero-shot      : consigne seule (ni préfixes ni schéma)
  schema         : consigne + préfixes + schéma du graphe + contraintes Corese
  schema+ex      : idem + 3 exemples question -> requête (différents des questions testées)
  schema+ex+fix  : idem + 1 tentative de correction si Corese renvoie une erreur ou 0 ligne

Prérequis : ANTHROPIC_API_KEY (ou un profil `ant auth login`), Java 21, tools/corese-command.jar,
rdf/nobel.ttl et rdf/wb.ttl générés.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import anthropic

ROOT = Path(__file__).resolve().parent.parent
LLM_DIR = ROOT / "llm"
RUNS = LLM_DIR / "runs"
CORESE = ROOT / "tools" / "corese-command.jar"
GRAPH = [ROOT / "rdf" / "nobel.ttl", ROOT / "rdf" / "wb.ttl"]

MODEL = "claude-opus-5-5"
CONFIGS = ["zero-shot", "schema", "schema+ex", "schema+ex+fix"]

client = anthropic.Anthropic()


# ---------- prompt ----------
def system_prompt(config: str) -> str:
    template = (LLM_DIR / "prompt.txt").read_text(encoding="utf-8")
    schema = (LLM_DIR / "schema.md").read_text(encoding="utf-8") if config != "zero-shot" else ""
    examples = (LLM_DIR / "examples.md").read_text(encoding="utf-8") if config.startswith("schema+ex") else ""
    return template.format(schema=schema, examples=examples).strip()


def ask_llm(system: str, messages: list[dict]) -> tuple[str, dict]:
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        output_config={"effort": "medium"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=system,
        messages=messages,
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"refus du modèle : {resp.stop_details}")
    text = "".join(b.text for b in resp.content if b.type == "text")
    meta = {"model": resp.model, "input_tokens": resp.usage.input_tokens,
            "output_tokens": resp.usage.output_tokens}
    return text, meta


def extract_query(text: str) -> str:
    text = text.lstrip("﻿")  # BOM ajouté par Set-Content -Encoding utf8 (PowerShell 5)
    m = re.search(r"```(?:sparql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


# ---------- Corese ----------
def run_query(query_file: Path) -> tuple[bool, str, list[list[str]]]:
    """Exécute une requête avec Corese-Command. Renvoie (ok, message, lignes CSV)."""
    cmd = ["java", "-jar", str(CORESE), "query", "-i", *map(str, GRAPH),
           "-q", str(query_file), "-of", "csv"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0 or out.lstrip().startswith("Error"):
        return False, out.strip()[:1500], []
    rows = list(csv.reader(io.StringIO(p.stdout.strip())))
    return True, "", rows


# ---------- comparaison avec la référence ----------
def to_num(v: str) -> float | None:
    try:
        return float(v)
    except ValueError:
        return None


def close(a: float, b: float) -> bool:
    """Tolérance : la référence arrondit (0,1 ou 0,01), le LLM pas forcément."""
    return abs(a - b) <= 0.06 or abs(a - b) <= 0.005 * max(abs(a), abs(b))


def compare(ref: list[list[str]], got: list[list[str]]) -> dict:
    """rappel  : part des entités de la référence (1re colonne) présentes dans le résultat ;
    valeurs : part des lignes de la référence retrouvées avec toutes leurs valeurs numériques ;
    identique : toutes les lignes retrouvées et même nombre de lignes ; même ordre : même classement."""
    ref_rows, got_rows = ref[1:], got[1:]
    ref_keys = [r[0] for r in ref_rows]
    got_cells = {c for r in got_rows for c in r}
    recall = sum(k in got_cells for k in ref_keys) / len(ref_keys) if ref_keys else 0.0

    def row_found(r: list[str]) -> bool:
        nums = [x for x in map(to_num, r[1:]) if x is not None]
        for g in got_rows:
            if r[0] in g:
                gnums = [x for x in map(to_num, g) if x is not None]
                if all(any(close(n, m) for m in gnums) for n in nums):
                    return True
        return False

    found = sum(row_found(r) for r in ref_rows)
    got_order = [next((c for c in g if c in ref_keys), None) for g in got_rows]
    got_order = [k for k in got_order if k is not None]
    return {"rows_ref": len(ref_rows), "rows_llm": len(got_rows),
            "recall_keys": round(recall, 2),
            "values_ok": round(found / len(ref_rows), 2) if ref_rows else 0.0,
            "identical": found == len(ref_rows) and len(got_rows) == len(ref_rows),
            "same_order": got_order[: len(ref_keys)] == ref_keys}


def write_csv(path: Path, ok: bool, rows: list[list[str]], err: str) -> None:
    if not ok:
        path.write_text("ERREUR\n" + err, encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows(rows)


# ---------- boucle principale ----------
def run_one(qid: str, question: str, config: str, ref_rows: list[list[str]] | None) -> dict:
    system = system_prompt(config)
    messages = [{"role": "user", "content": question}]
    text, meta = ask_llm(system, messages)
    query = extract_query(text)
    qfile = RUNS / f"{qid}_{config}.rq"
    qfile.write_text(query + "\n", encoding="utf-8")
    ok, err, rows = run_query(qfile)
    attempts = 1

    if config.endswith("+fix") and (not ok or len(rows) <= 1):
        feedback = (f"Corese a renvoyé l'erreur suivante :\n{err}" if not ok
                    else "La requête s'exécute mais ne renvoie aucune ligne.")
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": feedback + "\nCorrige la requête. "
                      "Réponds uniquement par la requête corrigée."}]
        text, meta2 = ask_llm(system, messages)
        meta["output_tokens"] += meta2["output_tokens"]
        meta["input_tokens"] += meta2["input_tokens"]
        query = extract_query(text)
        qfile.write_text(query + "\n", encoding="utf-8")
        ok, err, rows = run_query(qfile)
        attempts = 2

    write_csv(RUNS / f"{qid}_{config}.csv", ok, rows, err)
    result = {"qid": qid, "config": config, "syntax_ok": ok, "attempts": attempts,
              "error": err.splitlines()[0] if err else "", **meta}
    if ok and ref_rows is not None:
        result.update(compare(ref_rows, rows))
    return result


def write_table(results: list[dict], model: str = f"{MODEL} (API, effort medium)") -> None:
    lines = ["| Question | Config | Syntaxe OK | Essais | Lignes (réf / LLM) | Rappel entités | "
             "Lignes justes | Résultat identique | Même ordre |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        rows = f"{r.get('rows_ref', '-')} / {r.get('rows_llm', '-')}"
        yes = lambda k: ("oui" if r.get(k) else "non") if k in r else "-"
        lines.append(f"| {r['qid']} | {r['config']} | {'oui' if r['syntax_ok'] else 'non'} | "
                     f"{r['attempts']} | {rows} | {r.get('recall_keys', '-')} | {r.get('values_ok', '-')} | "
                     f"{yes('identical')} | {yes('same_order')} |")
    (LLM_DIR / "resultats_auto.md").write_text(
        f"Modèle : {model}\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    (LLM_DIR / "resultats_auto.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------- mode manuel (copier-coller dans un chat, sans clé API) ----------
MANUAL = LLM_DIR / "manual"


def full_prompt(config: str, question: str) -> str:
    return system_prompt(config) + "\n\n## Question\n" + question + "\n"


def manual_prepare(questions: list[dict]) -> None:
    MANUAL.mkdir(parents=True, exist_ok=True)
    for q in questions:
        for config in CONFIGS[:3]:
            base = MANUAL / f"{q['id']}_{config}"
            Path(f"{base}_prompt.txt").write_text(full_prompt(config, q["question"]), encoding="utf-8")
            rep = Path(f"{base}_reponse.txt")
            if not rep.exists():
                rep.write_text("", encoding="utf-8")
    model_file = MANUAL / "MODELE.txt"
    if not model_file.exists():
        model_file.write_text("", encoding="utf-8")
    print(f"""Prompts écrits dans {MANUAL}
Pour chaque fichier *_prompt.txt (9 fichiers) :
  1. ouvrir une NOUVELLE conversation dans le chat (sinon le LLM voit les essais précédents) ;
  2. coller tout le contenu du prompt ;
  3. coller la réponse complète du LLM dans le *_reponse.txt du même nom.
Écrire le nom exact du modèle utilisé dans MODELE.txt, puis lancer :
  python scripts/llm_sparql.py --evaluate""")


def manual_evaluate(questions: list[dict]) -> None:
    results, todo = [], []
    for q in questions:
        ok_ref, err_ref, ref_rows = run_query(ROOT / q["reference"])
        if not ok_ref:
            sys.exit(f"Requête de référence {q['reference']} en erreur : {err_ref}")
        for config in CONFIGS:
            src = "schema+ex" if config == "schema+ex+fix" else config
            rep = MANUAL / f"{q['id']}_{src}_reponse.txt"
            text = rep.read_text(encoding="utf-8").strip() if rep.exists() else ""
            if not text:
                if rep.name not in todo:
                    todo.append(rep.name)
                continue
            qfile = RUNS / f"{q['id']}_{config}.rq"
            qfile.write_text(extract_query(text) + "\n", encoding="utf-8")
            ok, err, rows = run_query(qfile)
            attempts = 1
            if config == "schema+ex+fix" and (not ok or len(rows) <= 1):
                fix_rep = MANUAL / f"{q['id']}_schema+ex+fix_reponse.txt"
                fix_text = fix_rep.read_text(encoding="utf-8").strip() if fix_rep.exists() else ""
                if not fix_text:
                    feedback = (f"Corese a renvoyé l'erreur suivante :\n{err}" if not ok
                                else "La requête s'exécute mais ne renvoie aucune ligne.")
                    (MANUAL / f"{q['id']}_schema+ex+fix_prompt.txt").write_text(
                        "(À coller dans la MÊME conversation que " f"{q['id']}_schema+ex)\n\n"
                        + feedback + "\nCorrige la requête. Réponds uniquement par la requête corrigée.\n",
                        encoding="utf-8")
                    fix_rep.write_text("", encoding="utf-8")
                    todo.append(fix_rep.name)
                    continue
                qfile.write_text(extract_query(fix_text) + "\n", encoding="utf-8")
                ok, err, rows = run_query(qfile)
                attempts = 2
            write_csv(RUNS / f"{q['id']}_{config}.csv", ok, rows, err)
            r = {"qid": q["id"], "config": config, "syntax_ok": ok, "attempts": attempts,
                 "error": err.splitlines()[0] if err else ""}
            if ok:
                r.update(compare(ref_rows, rows))
            print(f"[{q['id']} / {config}]", {k: r.get(k) for k in
                  ("syntax_ok", "attempts", "rows_llm", "recall_keys", "values_ok", "identical", "error")})
            results.append(r)
    model = (MANUAL / "MODELE.txt").read_text(encoding="utf-8").lstrip("﻿").strip() if (MANUAL / "MODELE.txt").exists() else ""
    write_table(results, model or "non renseigné (llm/manual/MODELE.txt)")
    if todo:
        print("\nRéponses encore manquantes :\n  " + "\n  ".join(todo))
    print(f"\nTableau : {LLM_DIR / 'resultats_auto.md'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="id de question (q1, q10, q19)")
    ap.add_argument("--ask", help="question libre, exécutée avec la config schema+ex+fix")
    ap.add_argument("--prepare", action="store_true", help="mode manuel : écrire les prompts à copier-coller")
    ap.add_argument("--evaluate", action="store_true", help="mode manuel : exécuter et évaluer les réponses collées")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    RUNS.mkdir(parents=True, exist_ok=True)

    if args.prepare or args.evaluate:
        questions = json.loads((LLM_DIR / "questions.json").read_text(encoding="utf-8"))
        if args.only:
            questions = [q for q in questions if q["id"] == args.only]
        (manual_prepare if args.prepare else manual_evaluate)(questions)
        return

    if args.ask:
        r = run_one("adhoc", args.ask, "schema+ex+fix", None)
        print((RUNS / "adhoc_schema+ex+fix.rq").read_text(encoding="utf-8"))
        print((RUNS / "adhoc_schema+ex+fix.csv").read_text(encoding="utf-8"))
        print(r)
        return

    questions = json.loads((LLM_DIR / "questions.json").read_text(encoding="utf-8"))
    if args.only:
        questions = [q for q in questions if q["id"] == args.only]
    results = []
    for q in questions:
        ok, err, ref_rows = run_query(ROOT / q["reference"])
        if not ok:
            sys.exit(f"Requête de référence {q['reference']} en erreur : {err}")
        for config in CONFIGS:
            print(f"[{q['id']} / {config}] ...", flush=True)
            r = run_one(q["id"], q["question"], config, ref_rows)
            print("   ", {k: r.get(k) for k in ("syntax_ok", "attempts", "rows_llm",
                                                 "recall_keys", "values_ok", "identical", "error")}, flush=True)
            results.append(r)
    write_table(results)
    print(f"\nTableau : {LLM_DIR / 'resultats_auto.md'}")


if __name__ == "__main__":
    try:
        main()
    except anthropic.AuthenticationError:
        sys.exit("Clé API refusée (401). Définir une vraie clé : "
                 '$env:ANTHROPIC_API_KEY = "sk-ant-api03-..." (console.anthropic.com > API Keys).')
    except anthropic.PermissionDeniedError as e:
        sys.exit(f"Accès refusé (403) : {e.message}")
    except anthropic.RateLimitError:
        sys.exit("Limite de débit atteinte (429). Réessayer dans une minute.")
    except anthropic.APIConnectionError:
        sys.exit("Impossible de joindre l'API Anthropic (réseau / proxy).")
