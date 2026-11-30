"""Étape 8 — Question en langage naturel → SPARQL (LLM) → exécution sur Corese-Server."""
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
LLM_DIR = ROOT / "llm"
PROMPT_FILE = LLM_DIR / "prompt.txt"
ENDPOINT = os.environ.get("SPARQL_ENDPOINT", "http://localhost:8080/sparql")
API_KEY = os.environ.get("LLM_API_KEY")  # jamais de clé en dur


def generate_sparql(question: str) -> str:
    """Appelle le LLM avec prompt.txt + question ; renvoie le texte brut."""
    raise NotImplementedError


def extract_query(text: str) -> str:
    """Retire les balises ```sparql ... ```."""
    m = re.search(r"```(?:sparql)?\s*(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()


def run_query(query: str) -> dict:
    """POST sur l'endpoint Corese-Server, résultats JSON."""
    r = requests.post(ENDPOINT, data={"query": query},
                      headers={"Accept": "application/sparql-results+json"}, timeout=120)
    r.raise_for_status()
    return r.json()


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit('usage: python scripts/llm_sparql.py <id> "<question>"')
    qid, question = sys.argv[1], sys.argv[2]
    query = extract_query(generate_sparql(question))
    (LLM_DIR / f"{qid}_generated.rq").write_text(query)
    # TODO: run_query + sauvegarde {qid}_results.json ; boucle de correction (bonus)


if __name__ == "__main__":
    main()
