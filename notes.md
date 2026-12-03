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

## Étape 2 — Exploration

### 2.1 Nobel (`laureates.json`)
**Chemins JSON confirmés** (lauréats 555 Mandela et 6 Marie Curie) :
- `id`, `knownName.en`, `gender`, `birth.date`, `birth.year`, `death.date`, `wikidata.id`
- `birth.place.countryNow.en`, `birth.place.countryNow.sameAs[0]`
- `nobelPrizes[].awardYear`, `.category.en`, `.portion`, `.motivation.en`, `.prizeStatus`
- `nobelPrizes[].affiliations[].name.en`, `.countryNow.en`, `.countryNow.sameAs[0]`
- Organisations : `orgName.en` au lieu de `knownName`, `founded` au lieu de `birth`.
- `countryNow.sameAs` = URL de **page** Wikidata (`https://www.wikidata.org/wiki/Q258`)
  → à convertir en IRI d'entité `http://www.wikidata.org/entity/Q258` pour `owl:sameAs`.
- `birth.place.country` = pays historique (Marie Curie : « Russian Empire ») vs `countryNow` = frontières actuelles (« Poland »)
  → on utilise `countryNow` (seul joignable avec la Banque mondiale) ; limite à discuter.

**Comptages**
| | Nombre |
|---|---|
| Entrées totales | 1028 |
| Personnes / organisations | 1000 / 28 |
| Personnes sans pays de naissance | 3 (Abdulrazak Gurnah, James A. Robinson, John M. Martinis) |
| Personnes avec date de décès | 697 |
| Personnes sans wikidata | 0 |
| Genre | 931 male / 69 female |
| Prix (personnes) | 1005 (5 personnes ont 2 prix) |
| Prix sans affiliation | 239 (Literature 123, Peace 109, sciences 7) |
| Affiliations (prix × org) | 856, 362 noms distincts, 3 sans `countryNow` |
| Années des prix | 1901–2026 |
| `prizeStatus` | received 1002, declined 2, restricted 1 |

- Catégories (6, comme attendu) : Physiology or Medicine 235, Physics 231, Chemistry 202, Literature 123, Peace 113, Economic Sciences 101.
- Portions : `1` (346), `1/2` (331), `1/3` (250), `1/4` (78).
- **Dates incomplètes** : 23 dates sur 1697 au format `AAAA-00-00` (mois/jour inconnus), toutes de ce seul format.
  → `xsd:date` invalide ; décision étape 3 : `birthDate` omis, mais on garde `birthYear` (xsd:integer, champ `birth.year`).

**Pays Nobel vs Banque mondiale** : 86 noms distincts (naissance + affiliations), 66 correspondent exactement à un nom WB.
20 à traiter dans `OVERRIDES` (nb naissances, nb affiliations) :
- USA (299, 453), Russia (29, 15), the Netherlands (20, 10), Czech Republic (6, 1), Egypt (6), Iran (3), South Korea (3),
  Turkey (4), Venezuela (2), Slovakia (1), Yemen (1), Vietnam (1), Democratic Republic of the Congo (1), East Timor (2),
  Saint Lucia (2) → nom WB différent (ex. « St. Lucia », « Korea, Rep. », « Turkiye »)
- Scotland (11), Northern Ireland (5) → GBR
- Faroe Islands (Denmark) (1) → FRO (existe à la WB)
- Guadeloupe, France (1) → FRA (Guadeloupe absente de la WB)
- **Taiwan (1) → absent de la Banque mondiale**, pas de jointure possible (à justifier).

### 2.2 Banque mondiale
- Racine `<wb:data pages="1" total="17024" lastupdated="2026-11-11" xmlns:wb="http://www.worldbank.org">`,
  une observation = `<wb:data>` avec `wb:indicator/@id`, `wb:country/@id` (ISO2), `wb:countryiso3code`, `wb:date`, `wb:value`.
- `countries.xml` : 296 entrées, 79 agrégats (`wb:region id="NA"`) → **217 vrais pays**.
- 262 zones par fichier d'indicateur (×64 années) dont des agrégats ; 320 observations ont un `countryiso3code` vide (5 zones).

| Fichier | Obs. | Agrégats | Valeur vide | **Gardées** (vrai pays + valeur) |
|---|---|---|---|---|
| population | 17 024 | 3 136 | 94 | 13 858 |
| rd | 17 024 | 3 136 | 13 855 | 2 437 (156 pays, 1996–2023) |
| lifeexp | 17 024 | 3 136 | 98 | 13 854 |
| gdp | 17 024 | 3 136 | 2 695 | 11 378 |

### Test namespace XML avec RMLMapper (fait en avance, cf. 3.3)
| Itérateur | Résultat |
|---|---|
| `/data/data` | **0 triplet** (silencieux, pas d'erreur !) |
| `/wb:data/wb:data` + références `wb:countryiso3code` | OK |
| `/*[local-name()='data']/*[local-name()='data']` | OK |
→ RMLMapper reconnaît le préfixe `wb:` déclaré dans le document. Le prétraitement peut garder le namespace
(itérateur `/wb:data/wb:data`) ou le retirer (itérateur `/data/data`) : choix à faire en étape 3.

## Étape 3 — Prétraitement (`python scripts/preprocess.py`)

### Sorties (`data/clean/`)
| Fichier | Contenu |
|---|---|
| `country_iso3.csv` | 86 noms de pays Nobel → ISO3 (colonnes nobelName, iso3, wbName, method, wikidata) |
| `countries.json` | 82 pays côté Nobel (iso3, nom WB, Q-id Wikidata) |
| `laureates.json` | 1000 personnes |
| `awards.json` | 1005 prix |
| `affiliations.json` | 856 (prix × affiliation), 383 organisations distinctes |
| `wb_clean.xml` | 41 527 observations (4 indicateurs fusionnés) |

### Décisions et chiffres (→ section 3 du rapport)
| Problème | Solution | Chiffres |
|---|---|---|
| Noms de pays différents Nobel / WB | match exact sur `wb:name`, sinon table `OVERRIDES` | 66 exacts, 19 overrides, 1 non trouvé (Taiwan, absent de la WB) |
| Sous-régions (Scotland, Northern Ireland, Guadeloupe) | rattachées au pays WB (GBR, FRA) ; Q-id Wikidata du pays, pas de la région | 3 noms |
| Organisations lauréates (ONU, Croix-Rouge…) | exclues : pas de naissance/décès/pays de naissance | 28 exclues |
| Lauréats sans pays de naissance | pas de `birthCountryIso3` | 3 + 1 (Taiwan) → **996/1000 = 99,6 %** ont un ISO3 |
| Dates `AAAA-00-00` | `birthDate` omis (xsd:date invalide), année gardée dans `birthYear` (xsd:integer) | 23 dates de naissance |
| `portion` en texte | `Fraction` → décimal (`1/3` → 0.333333) | 1005 prix |
| Catégories | slug : physics, chemistry, medicine, literature, peace, economics | 6 |
| Clé de prix | `{year}-{category}-{laureateId}` (unique, vérifié) | 0 doublon |
| Même nom d'org dans plusieurs villes (University of California…) | `orgKey` = slug(nom + ville) | 362 noms → 383 orgs |
| Prix sans affiliation | pas de ligne dans affiliations.json | 239 (surtout Literature/Peace) |
| Affiliations sans pays | pas de `orgCountryIso3` | 3 |
| Champs vides | supprimés (`compact`) → aucun triplet vide | — |
| Agrégats WB (World, Euro area…) | supprimés (ISO3 hors des 217 vrais pays) | 2 816 obs. par indicateur |
| `countryiso3code` vide | supprimé | 320 par indicateur |
| Valeurs vides | supprimées | pop 30, lifeexp 34, gdp 2 510, rd 11 451 |
| Namespace `wb:` | retiré ; structure `<data><obs>…</obs></data>` → itérateur `/data/obs` | — |
| 4 fichiers indicateurs | fusionnés dans `wb_clean.xml` → un seul triples map | 13 858 + 2 437 + 13 854 + 11 378 = 41 527 |

- Contrôle de jointure : **les 82 ISO3 côté Nobel ont tous des observations WB** (0 manquant).
- `country_iso3.csv` : la colonne `wikidata` vient de `countryNow.sameAs` (pas besoin d'interroger Wikidata P298).

## Étape 4 — Modélisation

### Vocabulaires
| Préfixe | IRI | Usage | Justification |
|---|---|---|---|
| `schema:` | https://schema.org/ | Person, Organization, Country, name, gender, birthDate, deathDate, affiliation, location | vocabulaire généraliste le plus réutilisé (LOV) |
| `qb:` | http://purl.org/linked-data/cube# | Observation | RDF Data Cube : recommandation W3C pour les statistiques |
| `sdmx-dimension:` / `sdmx-measure:` | purl.org/linked-data/sdmx/2009/… | refArea, refPeriod, obsValue | dimensions/mesure standard utilisées avec Data Cube |
| `owl:` | owl:sameAs | lien vers Wikidata (`wd:Q…`) | interopérabilité Linked Open Data |
| `rdfs:` | rdfs:label | libellés de catégories / indicateurs | — |
| `ex:` | http://example.org/nobel/ | NobelAward, Category, Indicator, received, laureate, year, category, portion, motivation, prizeStatus, birthCountry, birthYear, deathYear, city, indicator | rien d'adapté : `schema:award` est une propriété **texte** (pas de nœud), impossible d'y attacher année/discipline/part/affiliation |

### Classes et propriétés
- `schema:Person` —`ex:received`→ `ex:NobelAward` (inverse `ex:laureate`)
- `ex:NobelAward` : `ex:year` (int), `ex:category`→`ex:Category`, `ex:portion` (decimal), `ex:motivation` (@en), `ex:prizeStatus`, `schema:affiliation`→`schema:Organization`
- `schema:Organization` : `schema:name`, `ex:city`, `schema:location`→`schema:Country`
- `schema:Person` : `schema:name`, `schema:gender`, `schema:birthDate`/`deathDate` (xsd:date, seulement si complète), `ex:birthYear`/`ex:deathYear` (int), `ex:birthCountry`→`schema:Country`, `owl:sameAs`→Wikidata
- `qb:Observation` : `sdmx-dimension:refArea`→`schema:Country`, `sdmx-dimension:refPeriod` (int), `ex:indicator`→`ex:Indicator`, `sdmx-measure:obsValue` (decimal)
- `schema:Country` : `schema:name`, `owl:sameAs` → **IRI `ex:country/{iso3}` = clé de jointure entre les 2 sources**

### Stratégie d'IRI
| Ressource | IRI | Source |
|---|---|---|
| Lauréat | `ex:laureate/{id}` | Nobel |
| Prix | `ex:award/{year}-{category}-{laureateId}` | Nobel |
| Catégorie | `ex:category/{slug}` | Nobel |
| Organisation | `ex:org/{slug(nom+ville)}` | Nobel |
| Pays | `ex:country/{iso3}` | **les deux** |
| Indicateur | `ex:indicator/{code}` | WB |
| Observation | `ex:obs/{iso3}/{code}/{year}` | WB |

### Décisions
- **Prix = nœud séparé** : 5 lauréats ont 2 prix, chacun avec sa propre année, discipline, part, affiliation (ex. Curie : 1903 Physique ¼ sans affiliation, 1911 Chimie 1 Sorbonne).
- Lien prix → lauréat dans les deux sens (`ex:received` / `ex:laureate`) : requêtes plus simples à écrire (et pour le LLM).
- **Années en `xsd:integer`** partout (`ex:year`, `ex:birthYear`, `ex:deathYear`, `sdmx-dimension:refPeriod`).
  Test Corese (étape 4.4) : Corese accepte `xsd:gYear` dans les FILTER (`>=`, soustraction) et **joint même
  `"1993"^^xsd:gYear` avec `1993`** par variable partagée — comportement non standard (SPARQL = égalité de termes RDF ;
  Jena/GraphDB ne joindraient pas). → `xsd:integer` = portable, et comparaisons/soustractions garanties.
- `refPeriod` : normalement une IRI de période (ex. reference.data.gov.uk) ; on utilise un entier pour la jointure avec `ex:year` (simplification assumée).
- Valeurs en `xsd:decimal`.
- Pas de `qb:DataSet` / `qb:DataStructureDefinition` : hors besoin des questions (simplification à mentionner).

### Validation
- `rapport/exemple_cible.ttl` (Mandela + Curie + 2 observations) : **76 triplets**, chargé sans erreur dans Corese.
- Requête de jointure test (lauréat → pays de naissance → population l'année du prix) : Mandela, 1993, 43 297 156 ✔

## Étape 5 — Mappings RML

### `mappings/nobel-mapping.ttl` (JSONPath, itérateur `$[*]`)
| Triples map | Source | Sujet | Produit |
|---|---|---|---|
| LaureateMap | laureates.json | `ex:laureate/{id}` | schema:Person, name, gender, birthDate/deathDate (xsd:date), ex:birthYear/deathYear (xsd:integer), ex:birthCountry, owl:sameAs wd: |
| AwardMap | awards.json | `ex:award/{awardKey}` | ex:NobelAward, ex:year, ex:category, ex:portion (decimal), ex:motivation (@en), ex:prizeStatus, ex:laureate |
| ReceivedMap | awards.json | `ex:laureate/{laureateId}` | ex:received (lien inverse) |
| CategoryMap | awards.json | `ex:category/{category}` | ex:Category, rdfs:label (@en) |
| AffiliationMap | affiliations.json | `ex:award/{awardKey}` | schema:affiliation |
| OrganizationMap | affiliations.json | `ex:org/{orgKey}` | schema:Organization, name, ex:city, schema:location |
| CountryMap | countries.json | `ex:country/{iso3}` | schema:Country, name, owl:sameAs wd: |

### `mappings/wb-mapping.ttl` (XPath)
| Triples map | Itérateur | Sujet | Produit |
|---|---|---|---|
| ObservationMap | `/data/obs` | `ex:obs/{countryiso3code}/{indicator/@id}/{date}` | qb:Observation, refArea, refPeriod (xsd:integer), ex:indicator, obsValue (xsd:decimal) |
| IndicatorMap | `/data/obs/indicator` | `ex:indicator/{@id}` | ex:Indicator, rdfs:label (référence `.` = texte du nœud) |
| WBCountryMap | `/data/obs` | `ex:country/{countryiso3code}` | schema:Country, schema:name |

### Choix
- Pas de `rr:parentTriplesMap`/`rr:joinCondition` : les liens se font par **templates d'IRI identiques** (ex. `ex:country/{iso3}`
  dans les deux mappings) → plus simple, plus rapide, et c'est ce qui fait la jointure inter-sources.
- Champ absent du JSON (ex. `birthDate` incomplet supprimé au prétraitement) → RMLMapper ne génère pas le triplet.
- Les doublons (même pays/indicateur répété à chaque observation) sont dédoublonnés par RMLMapper.
- Noms de pays : `countries.json` utilise déjà le nom WB → les deux sources donnent le **même** `schema:name` (pas de doublon).

### Test sur échantillon (`python scripts/make_sample.py` → `data/sample/`)
- 3 lauréats (555 Mandela, 6 Curie, 1004 Gurnah — date incomplète), 4 prix, 1 affiliation, 3 pays, 10 observations.
- Nobel : 77 triplets, WB : 64, fusion : **135** (6 triplets pays communs aux deux sources).
- Comparaison avec `rapport/exemple_cible.ttl` (rdflib) : **76/76 triplets cibles générés, 0 triplet en trop** sur les mêmes sujets.
- Gurnah : `ex:birthYear 1948`, pas de `schema:birthDate` ✔ ; aucune IRI avec `{`, `None` ni littéral vide.
- Données complètes : 0 valeur WB non décimale (pas de notation 1E5), années toutes sur 4 chiffres, portions ∈ {0.25, 0.333333, 0.5, 1.0}.
