import json
from pathlib import Path

from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
SAMPLE = ROOT / "data" / "sample"

LAUREATES = {"555", "6", "1004"}
OBS = {
    ("ZAF", "SP.POP.TOTL", "1993"), ("POL", "SP.DYN.LE00.IN", "1960"),
    ("ZAF", "SP.DYN.LE00.IN", "1993"), ("POL", "SP.POP.TOTL", "1960"),
    ("FRA", "SP.POP.TOTL", "2020"), ("FRA", "GB.XPD.RSDV.GD.ZS", "2020"),
    ("FRA", "SP.DYN.LE00.IN", "2020"), ("FRA", "NY.GDP.PCAP.CD", "2020"),
    ("ZAF", "GB.XPD.RSDV.GD.ZS", "2016"), ("POL", "NY.GDP.PCAP.CD", "2000"),
}


def load(name):
    return json.loads((CLEAN / name).read_text(encoding="utf-8"))


def dump(name, rows):
    (SAMPLE / name).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    SAMPLE.mkdir(exist_ok=True)
    laureates = [l for l in load("laureates.json") if l["id"] in LAUREATES]
    awards = [a for a in load("awards.json") if a["laureateId"] in LAUREATES]
    keys = {a["awardKey"] for a in awards}
    affiliations = [a for a in load("affiliations.json") if a["awardKey"] in keys]
    isos = {l.get("birthCountryIso3") for l in laureates} | {a.get("orgCountryIso3") for a in affiliations} | {o[0] for o in OBS}
    countries = [c for c in load("countries.json") if c["iso3"] in isos]
    for name, rows in [("laureates.json", laureates), ("awards.json", awards),
                       ("affiliations.json", affiliations), ("countries.json", countries)]:
        dump(name, rows)

    root = etree.parse(str(CLEAN / "wb_clean.xml")).getroot()
    out = etree.Element("data")
    for o in root:
        if (o.findtext("countryiso3code"), o.find("indicator").get("id"), o.findtext("date")) in OBS:
            out.append(o)
    etree.ElementTree(out).write(str(SAMPLE / "wb_clean.xml"), encoding="utf-8",
                                 xml_declaration=True, pretty_print=True)
    print(f"sample: {len(laureates)} lauréats, {len(awards)} prix, {len(affiliations)} affiliations, "
          f"{len(countries)} pays, {len(out)} observations")


if __name__ == "__main__":
    main()
