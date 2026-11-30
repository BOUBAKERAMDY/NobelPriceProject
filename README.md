# NobelPriceProject — Prix Nobel × Banque mondiale (RML)

Intégration de l'API Nobel (JSON) et de l'API Banque mondiale (XML) en un graphe RDF via RML,
interrogé en SPARQL (Corese), avec un prototype LLM question → SPARQL.

## Prérequis
- Java ≥ 21 (`brew install openjdk@21`)
- `tools/rmlmapper.jar` (RMLMapper 8.1.0) et `tools/corese-command.jar` (Corese-Command 4.6.2) — non versionnés
- Python 3 : `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`

## Lancer
```bash
./run.sh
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
llm/            prompt.txt, requêtes générées, resultats.md
screenshots/    captures Corese
rapport/        rapport.md, exemple_cible.ttl
```
