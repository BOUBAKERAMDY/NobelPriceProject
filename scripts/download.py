"""Étape 1 — Télécharge les données brutes (Nobel JSON + Banque mondiale XML) dans data/raw/."""
from __future__ import annotations
import json
import re
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

NOBEL_BASE = "https://api.nobelprize.org/2.1"
NOBEL_ENDPOINTS = {
    "laureates.json": "laureates",
    "nobelPrizes.json": "nobelPrizes",  # optionnel
}
PAGE_SIZE = 1000

WB_BASE = "https://api.worldbank.org/v2/country/all/indicator/{code}?date=1960:2023&per_page=20000"
WB_INDICATORS = {
    "population.xml": "SP.POP.TOTL",       # Q1
    "rd.xml": "GB.XPD.RSDV.GD.ZS",         # Q10
    "lifeexp.xml": "SP.DYN.LE00.IN",       # Q19
    "gdp.xml": "NY.GDP.PCAP.CD",           # bonus
}
WB_COUNTRIES_URL = "https://api.worldbank.org/v2/country?per_page=400"

HEADERS = {"User-Agent": "student-rml-project/1.0"}


def fetch(url: str, params: dict | None = None) -> requests.Response:
    r = requests.get(url, params=params, headers=HEADERS, timeout=120)
    r.raise_for_status()
    return r


def download_nobel() -> None:
    """Pagine avec offset tant que meta.count n'est pas atteint, fusionne en un seul fichier."""
    for filename, endpoint in NOBEL_ENDPOINTS.items():
        items, offset = [], 0
        while True:
            data = fetch(f"{NOBEL_BASE}/{endpoint}", {"limit": PAGE_SIZE, "offset": offset}).json()
            items.extend(data[endpoint])
            total = data["meta"]["count"]
            offset += PAGE_SIZE
            if offset >= total:
                break
        assert len(items) == total, f"{endpoint}: {len(items)} reçus / {total} attendus"
        out = {"meta": {"count": total, "source": f"{NOBEL_BASE}/{endpoint}"}, endpoint: items}
        (RAW / filename).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {filename:18} {total:5} entrées")


def check_wb_xml(content: bytes, name: str) -> None:
    """Vérifie que la réponse est bien une page unique de données (pas un message d'erreur)."""
    head = content[:600].decode("utf-8", "replace")
    if "<wb:error" in head or "<wb:message" in head:
        raise RuntimeError(f"{name}: l'API a renvoyé une erreur :\n{head}")
    pages = re.search(r'pages="(\d+)"', head)
    total = re.search(r'total="(\d+)"', head)
    if not pages or pages.group(1) != "1":
        raise RuntimeError(f"{name}: pages={pages and pages.group(1)} — augmenter per_page")
    print(f"  {name:18} {int(total.group(1)):6} observations, pages=1")


def download_worldbank() -> None:
    for filename, code in WB_INDICATORS.items():
        content = fetch(WB_BASE.format(code=code)).content
        check_wb_xml(content, filename)
        (RAW / filename).write_bytes(content)
    content = fetch(WB_COUNTRIES_URL).content
    check_wb_xml(content, "countries.xml")
    (RAW / "countries.xml").write_bytes(content)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    print("Nobel :")
    download_nobel()
    print("Banque mondiale :")
    download_worldbank()
    print(f"\nTéléchargé le {date.today().isoformat()}")
    for f in sorted(RAW.glob("*.*")):
        print(f"  {f.name:18} {f.stat().st_size / 1e6:6.2f} Mo")


if __name__ == "__main__":
    main()
