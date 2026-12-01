# Pipeline complet sous Windows (PowerShell). Équivalent de run.sh.
# Prérequis : Java >= 21, Python 3 avec requirements.txt, tools/rmlmapper.jar, tools/corese-command.jar
# Option : -SkipDownload pour réutiliser data/raw au lieu de réinterroger les API.
param([switch]$SkipDownload)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not $SkipDownload) { python scripts/download.py }
python scripts/preprocess.py
java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle
java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl    -o rdf/wb.ttl    -s turtle
foreach ($q in "sanity", "q1", "q10", "q19") {
    Write-Host "`n===== $q"
    java -jar tools/corese-command.jar query -i rdf/nobel.ttl rdf/wb.ttl -q "queries/$q.rq" -of csv
}
