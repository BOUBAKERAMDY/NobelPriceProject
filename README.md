# NobelPriceProject — Prix Nobel × Banque mondiale (RML)

Intégration de l'API Nobel (JSON) et de l'API Banque mondiale (XML) en un graphe RDF via RML,
interrogé en SPARQL (Corese), avec un prototype LLM question → SPARQL.

## Prérequis
- Java ≥ 21
- `tools/rmlmapper.jar` (RMLMapper 8.1.0) et `tools/corese-command.jar` (Corese-Command 4.6.2) — non versionnés
- Python 3 : `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`

## Lancer
```bash
./run.sh --skip-download                                         # Linux / macOS
powershell -ExecutionPolicy Bypass -File run.ps1 -SkipDownload   # Windows
```
Sans l'option, les données sont retéléchargées depuis les API (les résultats peuvent alors changer).

Prototype LLM (nécessite `ANTHROPIC_API_KEY`) :
```bash
python scripts/llm_sparql.py                    # 3 questions x 4 configurations -> llm/resultats_auto.md
python scripts/llm_sparql.py --ask "Combien de lauréates en physique ?"
```
Sans clé API (copier-coller dans un chat) :
```bash
python scripts/llm_sparql.py --prepare     # écrit llm/manual/*_prompt.txt
# coller chaque prompt dans une nouvelle conversation, la réponse dans *_reponse.txt
python scripts/llm_sparql.py --evaluate    # exécute dans Corese, compare aux références
```

## Structure
```
data/raw/       réponses brutes des API
data/clean/     sorties du prétraitement (entrées RML)
data/sample/    petit échantillon pour tester les mappings
scripts/        download.py, preprocess.py, llm_sparql.py
mappings/       nobel-mapping.ttl (JSONPath), wb-mapping.ttl (XPath)
rdf/            graphes générés
queries/        sanity.rq, q1.rq, q10.rq, q19.rq
llm/            prompt.txt, schema.md, examples.md, questions.json, runs/ (requêtes générées), resultats
screenshots/    captures Corese
rapport/        rapport.md, exemple_cible.ttl
```
