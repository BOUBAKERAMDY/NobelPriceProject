#!/usr/bin/env bash
# Relance toute la chaîne depuis zéro (étape 10).
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/opt/openjdk@21/bin:$PATH"
source .venv/bin/activate

python scripts/download.py
python scripts/preprocess.py
java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle
java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl    -o rdf/wb.ttl    -s turtle
java -jar tools/corese-command.jar query -i rdf/nobel.ttl rdf/wb.ttl -q queries/sanity.rq
