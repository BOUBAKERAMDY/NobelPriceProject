"""Étape 3 — Nettoie data/raw/ → data/clean/ (entrées des mappings RML)."""
from __future__ import annotations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"

CATEGORY_SLUGS = {
    "Physics": "physics",
    "Chemistry": "chemistry",
    "Physiology or Medicine": "medicine",
    "Literature": "literature",
    "Peace": "peace",
    "Economic Sciences": "economics",
}

# Noms de pays Nobel qui ne matchent pas directement les noms Banque mondiale
OVERRIDES: dict[str, str] = {
    # "USA": "USA",
    # "the Netherlands": "NLD",
    # "Russia": "RUS",
}


# ---------- 3.1 Pays ----------
def build_country_table() -> dict[str, str]:
    """nom → ISO3 depuis countries.xml (hors agrégats) + OVERRIDES ; écrit country_iso3.csv."""
    raise NotImplementedError


# ---------- 3.2 Nobel ----------
def parse_portion(p: str) -> float:
    """'1/2' → 0.5, '1' → 1.0"""
    raise NotImplementedError


def clean_date(d: str | None) -> str | None:
    """'1918-00-00' → décision à prendre (année seule ou None)."""
    raise NotImplementedError


def slugify(s: str) -> str:
    """Clé propre pour ex:org/{orgKey} (sans espaces ni accents)."""
    raise NotImplementedError


def preprocess_nobel(iso3: dict[str, str]) -> None:
    """Écrit laureates.json, awards.json, affiliations.json (personnes uniquement)."""
    raise NotImplementedError


# ---------- 3.3 Banque mondiale ----------
def preprocess_worldbank(valid_iso3: set[str]) -> None:
    """Retire agrégats, valeurs vides, sans ISO3 ; écrit population.xml, rd.xml, lifeexp.xml."""
    raise NotImplementedError


# ---------- 3.4 Stats ----------
def print_stats() -> None:
    raise NotImplementedError


def main() -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    iso3 = build_country_table()
    preprocess_nobel(iso3)
    preprocess_worldbank(set(iso3.values()))
    print_stats()


if __name__ == "__main__":
    main()
