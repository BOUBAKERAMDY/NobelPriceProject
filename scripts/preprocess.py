from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from fractions import Fraction
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"

WB_NS = {"wb": "http://www.worldbank.org"}
WB_FILES = ["population.xml", "rd.xml", "lifeexp.xml", "gdp.xml"]

CATEGORY_SLUGS = {
    "Physics": "physics",
    "Chemistry": "chemistry",
    "Physiology or Medicine": "medicine",
    "Literature": "literature",
    "Peace": "peace",
    "Economic Sciences": "economics",
}

OVERRIDES: dict[str, str] = {
    "USA": "USA",
    "Russia": "RUS",
    "the Netherlands": "NLD",
    "Czech Republic": "CZE",
    "Egypt": "EGY",
    "Iran": "IRN",
    "South Korea": "KOR",
    "Turkey": "TUR",
    "Venezuela": "VEN",
    "Slovakia": "SVK",
    "Yemen": "YEM",
    "Vietnam": "VNM",
    "Democratic Republic of the Congo": "COD",
    "East Timor": "TLS",
    "Saint Lucia": "LCA",
    "Scotland": "GBR",
    "Northern Ireland": "GBR",
    "Faroe Islands (Denmark)": "FRO",
    "Guadeloupe, France": "FRA",
}
SUBREGIONS = {"Scotland", "Northern Ireland", "Guadeloupe, France"}

FULL_DATE = re.compile(r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])")

stats: Counter = Counter()


def get(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def wikidata_qid(same_as) -> str | None:
    if isinstance(same_as, str):
        same_as = [same_as]
    for url in same_as or []:
        m = re.search(r"wikidata\.org/wiki/(Q\d+)", url)
        if m:
            return m.group(1)
    return None


def parse_portion(p: str) -> float:
    return round(float(Fraction(p)), 6)


def clean_date(d: str | None) -> str | None:
    return d if d and FULL_DATE.fullmatch(d) else None


def year_of(d: str | None) -> int | None:
    return int(d[:4]) if d else None


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def compact(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in (None, "", [])}


def write_json(name: str, rows: list[dict]) -> None:
    (CLEAN / name).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def wb_real_countries() -> dict[str, str]:
    root = etree.parse(str(RAW / "countries.xml")).getroot()
    return {
        c.get("id"): c.findtext("wb:name", namespaces=WB_NS)
        for c in root.findall("wb:country", WB_NS)
        if c.find("wb:region", WB_NS).get("id") != "NA"
    }


def build_country_table(laureates: list[dict], wb: dict[str, str]) -> dict[str, str]:
    name_to_iso3 = {name: iso3 for iso3, name in wb.items()}

    seen: dict[str, str | None] = {}
    for l in laureates:
        places = [get(l, "birth", "place", "countryNow")]
        places += [a.get("countryNow") for p in l["nobelPrizes"] for a in (p.get("affiliations") or [])]
        for c in places:
            if c and c.get("en"):
                seen.setdefault(c["en"], wikidata_qid(c.get("sameAs")))

    table, rows = {}, []
    for name in sorted(seen):
        if name in name_to_iso3:
            iso3, method = name_to_iso3[name], "exact"
        elif name in OVERRIDES:
            iso3, method = OVERRIDES[name], "override"
        else:
            iso3, method = "", "unmatched"
        if iso3:
            assert iso3 in wb, f"{name} → {iso3} absent de la Banque mondiale"
            table[name] = iso3
        stats[f"country_{method}"] += 1
        rows.append({"nobelName": name, "iso3": iso3, "wbName": wb.get(iso3, ""),
                     "method": method, "wikidata": seen[name] or ""})

    with open(CLEAN / "country_iso3.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    qids = {r["iso3"]: r["wikidata"] for r in rows
            if r["iso3"] and r["wikidata"] and r["nobelName"] not in SUBREGIONS}
    countries = [compact({"iso3": iso3, "name": wb[iso3], "wikidataId": qids.get(iso3)})
                 for iso3 in sorted(set(table.values()))]
    write_json("countries.json", countries)
    return table


def preprocess_nobel(laureates: list[dict], iso3: dict[str, str]) -> None:
    people, awards, affiliations = [], [], []
    for l in laureates:
        if "orgName" in l:
            stats["orgs_excluded"] += 1
            continue

        birth_country = get(l, "birth", "place", "countryNow")
        birth_iso3 = iso3.get(get(birth_country, "en")) if birth_country else None
        if not birth_country:
            stats["persons_no_birth_country"] += 1
        elif not birth_iso3:
            stats["persons_birth_country_unmatched"] += 1

        birth, death = get(l, "birth", "date"), get(l, "death", "date")
        for k, d in (("birth", birth), ("death", death)):
            if d and not clean_date(d):
                stats[f"{k}_date_incomplete"] += 1

        people.append(compact({
            "id": l["id"],
            "name": get(l, "knownName", "en"),
            "gender": l.get("gender"),
            "birthDate": clean_date(birth),
            "birthYear": year_of(birth),
            "deathDate": clean_date(death),
            "deathYear": year_of(death),
            "birthCountryIso3": birth_iso3,
            "wikidataId": get(l, "wikidata", "id"),
        }))

        for p in l["nobelPrizes"]:
            category = CATEGORY_SLUGS[p["category"]["en"]]
            award_key = f"{p['awardYear']}-{category}-{l['id']}"
            awards.append(compact({
                "awardKey": award_key,
                "laureateId": l["id"],
                "year": int(p["awardYear"]),
                "category": category,
                "categoryLabel": p["category"]["en"],
                "portion": parse_portion(p["portion"]),
                "motivation": get(p, "motivation", "en"),
                "prizeStatus": p.get("prizeStatus"),
            }))
            if not p.get("affiliations"):
                stats["awards_no_affiliation"] += 1
            for a in p.get("affiliations") or []:
                name = get(a, "name", "en")
                city = get(a, "cityNow", "en") or get(a, "city", "en")
                org_iso3 = iso3.get(get(a, "countryNow", "en"))
                if not org_iso3:
                    stats["affiliations_no_country"] += 1
                affiliations.append(compact({
                    "awardKey": award_key,
                    "orgName": name,
                    "orgKey": slugify(f"{name} {city or ''}"),
                    "orgCity": city,
                    "orgCountryIso3": org_iso3,
                }))

    stats["persons"] = len(people)
    stats["awards"] = len(awards)
    stats["affiliations"] = len(affiliations)
    stats["organisations_distinct"] = len({a["orgKey"] for a in affiliations})
    stats["persons_with_birth_iso3"] = sum("birthCountryIso3" in p for p in people)
    write_json("laureates.json", people)
    write_json("awards.json", awards)
    write_json("affiliations.json", affiliations)


def preprocess_worldbank(wb: dict[str, str]) -> None:
    out = etree.Element("data")
    for fname in WB_FILES:
        root = etree.parse(str(RAW / fname)).getroot()
        for o in root.findall("wb:data", WB_NS):
            iso = (o.findtext("wb:countryiso3code", namespaces=WB_NS) or "").strip()
            val = (o.findtext("wb:value", namespaces=WB_NS) or "").strip()
            if not iso:
                stats[f"wb_{fname}_no_iso3"] += 1
                continue
            if iso not in wb:
                stats[f"wb_{fname}_aggregate"] += 1
                continue
            if not val:
                stats[f"wb_{fname}_empty"] += 1
                continue
            ind = o.find("wb:indicator", WB_NS)
            obs = etree.SubElement(out, "obs")
            etree.SubElement(obs, "indicator", id=ind.get("id")).text = ind.text
            etree.SubElement(obs, "countryiso3code").text = iso
            etree.SubElement(obs, "country").text = wb[iso]
            etree.SubElement(obs, "date").text = o.findtext("wb:date", namespaces=WB_NS)
            etree.SubElement(obs, "value").text = val
            stats[f"wb_{fname}_kept"] += 1
    etree.ElementTree(out).write(str(CLEAN / "wb_clean.xml"), encoding="utf-8",
                                 xml_declaration=True, pretty_print=True)
    stats["wb_obs_kept"] = len(out)


def check_join() -> None:
    wb_iso = {o.findtext("countryiso3code") for o in etree.parse(str(CLEAN / "wb_clean.xml")).getroot()}
    nobel_iso = {c["iso3"] for c in json.loads((CLEAN / "countries.json").read_text())}
    missing = sorted(nobel_iso - wb_iso)
    stats["nobel_iso3_without_wb_obs"] = len(missing)
    if missing:
        print("  ISO3 Nobel sans observation WB :", missing)


def print_stats() -> None:
    print("\nStatistiques du prétraitement :")
    for k in sorted(stats):
        print(f"  {k:40} {stats[k]}")
    pct = 100 * stats["persons_with_birth_iso3"] / stats["persons"]
    print(f"\n  Lauréats avec ISO3 de naissance : {pct:.1f} %")
    assert pct >= 95, "moins de 95 % des lauréats ont un ISO3 de naissance"


def main() -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    laureates = json.loads((RAW / "laureates.json").read_text(encoding="utf-8"))["laureates"]
    wb = wb_real_countries()
    iso3 = build_country_table(laureates, wb)
    preprocess_nobel(laureates, iso3)
    preprocess_worldbank(wb)
    check_join()
    print_stats()


if __name__ == "__main__":
    main()
