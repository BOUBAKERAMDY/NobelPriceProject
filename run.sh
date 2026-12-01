#!/usr/bin/env bash
# Pipeline complet (Linux / macOS). Sous Windows : run.ps1.
# Option : --skip-download pour réutiliser data/raw.
set -euo pipefail
cd "$(dirname "$0")"
[ -d /opt/homebrew/opt/openjdk@21/bin ] && export PATH="/opt/homebrew/opt/openjdk@21/bin:$PATH"
[ -f .venv/bin/activate ] && source .venv/bin/activate

[ "${1:-}" = "--skip-download" ] || python scripts/download.py
python scripts/preprocess.py
java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle
java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl    -o rdf/wb.ttl    -s turtle
for q in sanity q1 q10 q19; do
  echo "===== $q"
  java -jar tools/corese-command.jar query -i rdf/nobel.ttl rdf/wb.ttl -q "queries/$q.rq" -of csv
done
