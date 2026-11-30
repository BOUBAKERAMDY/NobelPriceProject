# Notes de travail

## Étape 0 — Environnement (30/11/2026)
- Java : OpenJDK 21.0.13 (Homebrew `openjdk@21`, keg-only) → `/opt/homebrew/opt/openjdk@21/bin/java`
- RMLMapper 8.1.0 (r380) → `tools/rmlmapper.jar`
- Corese-GUI : version déjà installée sur la machine (le jar 5.0.1 exige Java 25, class file 69)
- Corese-Command 4.6.2 (core 4.6.4) → `tools/corese-command.jar`
- Python 3.9.6, venv `.venv` : requests, lxml, pandas 2.3.3

### Commandes
```bash
export PATH="/opt/homebrew/opt/openjdk@21/bin:$PATH"
java -jar tools/rmlmapper.jar -m mappings/x.ttl -o rdf/x.ttl -s turtle
java -jar tools/corese-command.jar query -i rdf/x.ttl -q queries/q.rq
source .venv/bin/activate
```

### Pièges rencontrés
- RMLMapper 8.1 refuse les IRI relatives (`<#LaureateMap>`) : « Not a valid (absolute) IRI ».
  → mettre `@base <http://example.org/mapping/> .` en tête de chaque mapping.
- Corese-Command : la sous-commande est `query` (pas `sparql`).
- Corese renvoie les littéraux simples typés `xsd:string` explicitement (normal en RDF 1.1).
- RMLMapper 8.1 résout `rml:source` **relativement au fichier de mapping**, pas au dossier courant.
  → dans `mappings/*.ttl`, écrire `rml:source "../data/clean/xxx.json"`.

## Étape 1 — Téléchargement (30/11/2026, `python scripts/download.py`)
| Fichier | Source | Volume |
|---|---|---|
| laureates.json | api.nobelprize.org/2.1/laureates | 1028 lauréats (dont 28 organisations) |
| nobelPrizes.json | api.nobelprize.org/2.1/nobelPrizes | 688 prix |
| population.xml | SP.POP.TOTL, 1960–2023 | 17 024 obs., 16 930 non vides |
| rd.xml | GB.XPD.RSDV.GD.ZS | 17 024 obs., **3 169 non vides, 1996–2023** |
| lifeexp.xml | SP.DYN.LE00.IN | 17 024 obs., 16 926 non vides |
| gdp.xml | NY.GDP.PCAP.CD | 17 024 obs., 14 329 non vides |
| countries.xml | /v2/country | 296 entrées dont 79 agrégats (region id="NA") |

- Toutes les réponses WB tiennent en `pages="1"` avec `per_page=20000`.
- Namespace XML WB : `xmlns:wb="http://www.worldbank.org"` (racine `wb:data`, observations `wb:data`).
- 17 024 = 266 « pays » (agrégats inclus) × 64 années.
- Pagination Nobel par `offset` implémentée (count > 1000 → 2 pages pour les lauréats).
