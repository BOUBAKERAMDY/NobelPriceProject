# Projet RML : Prix Nobel × Banque mondiale

**Auteurs** : Imane Amraoui, Boubaker Amdyoun — Ingénierie des connaissances, Université Côte d'Azur,
décembre 2026. Code : https://github.com/BOUBAKERAMDY/NobelPriceProject

Intégration de l'API Nobel (JSON) et de l'API Indicateurs de la Banque mondiale (XML) en un graphe RDF
avec RML (RMLMapper 8.1.0), interrogé en SPARQL dans Corese, puis prototype LLM question → SPARQL.

## 1. Scénario

Question générale : **la recherche se paie-t-elle en prix Nobel ?** Les pays qui investissent dans la
recherche, ou qui sont riches et peuplés, produisent-ils ou attirent-ils plus de lauréats ?

Aucune des deux sources ne répond seule :
- l'API Nobel dit qui a reçu quel prix, quelle année, où le lauréat est né et à quelle institution il
  était affilié, mais ne contient aucune donnée sur les pays ;
- la Banque mondiale donne population, dépense de R&D, espérance de vie et PIB par pays et par année,
  mais ne sait rien des lauréats.

**Jointure** : par le pays. Les deux mappings construisent la même IRI `ex:country/{ISO3}`
(ex. `http://example.org/nobel/country/FRA`). Côté Nobel, le code ISO3 est ajouté au prétraitement
(section 3) ; côté Banque mondiale, il est présent dans chaque observation (`countryiso3code`).
Pour les jointures « l'année du prix », l'année est aussi partagée : `ex:year` (prix) et
`sdmx-dimension:refPeriod` (observation) sont tous deux des `xsd:integer`.

## 2. Sources

| Source | URL | Format | Volume (téléchargé le 30/11/2026) |
|---|---|---|---|
| Lauréats Nobel | `https://api.nobelprize.org/2.1/laureates?limit=1000` (+ `offset`) | JSON | 1 028 entrées (1 000 personnes, 28 organisations) |
| Population | `https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?date=1960:2023&per_page=20000` | XML | 17 024 observations |
| R&D (% PIB) | idem, `GB.XPD.RSDV.GD.ZS` | XML | 17 024 obs., 3 169 non vides (1996-2023) |
| Espérance de vie | idem, `SP.DYN.LE00.IN` | XML | 17 024 obs. |
| PIB par habitant | idem, `NY.GDP.PCAP.CD` | XML | 17 024 obs. |
| Liste des pays | `https://api.worldbank.org/v2/country?per_page=400` | XML | 296 entrées dont 79 agrégats |

Les deux sources sont indépendantes (Fondation Nobel / Banque mondiale), réelles et accessibles par API
web. Script : `scripts/download.py`. Sans `per_page=20000`, la Banque mondiale ne renvoie que 50 lignes.

## 3. Prétraitement (`scripts/preprocess.py`)

| Problème | Solution | Chiffres |
|---|---|---|
| Le pays est un **nom** côté Nobel (« USA », « the Netherlands ») et un **code ISO3** côté Banque mondiale | Correspondance exacte avec les noms de `countries.xml`, sinon table `OVERRIDES` écrite à la main. Résultat dans `data/clean/country_iso3.csv` | 86 noms : 66 exacts, 19 par override, 1 introuvable (Taiwan, absent de la Banque mondiale) |
| Sous-régions (Scotland, Northern Ireland, Guadeloupe) | Rattachées au pays (GBR, FRA) | 3 noms |
| Frontières : `birth.place.country` = pays historique (« Russian Empire ») | On prend `countryNow` (frontières actuelles), seul joignable avec la Banque mondiale | Marie Curie → Pologne |
| Organisations lauréates (Croix-Rouge, ONU…) | Exclues : ni naissance, ni décès, ni pays de naissance | 28 |
| Lauréats sans pays de naissance | Pas de triplet `ex:birthCountry` | 4 (dont Taiwan) → 99,6 % des personnes ont un ISO3 |
| Dates incomplètes `AAAA-00-00` (invalide en `xsd:date`) | `schema:birthDate` omis, année conservée dans `ex:birthYear` | 23 dates |
| JSON imbriqué : chaque lauréat a une liste `nobelPrizes[]` contenant elle-même `affiliations[]` | Aplatissement : `awards.json` (une ligne par prix), `affiliations.json` (une ligne par couple prix × organisation) | 1 005 prix, 856 affiliations |
| `portion` en texte (« 1/3 ») | Converti en décimal | 0.25 / 0.333333 / 0.5 / 1.0 |
| Catégories en texte (« Physiology or Medicine ») | Slug : physics, chemistry, medicine, literature, peace, economics | 6 |
| Même nom d'organisation dans plusieurs villes (University of California…) | Clé = slug(nom + ville) | 362 noms → 383 organisations |
| Agrégats Banque mondiale (« World », « Euro area », « High income »…) | Supprimés : ISO3 absent des 217 vrais pays | 2 816 obs. par indicateur |
| Valeurs vides `<wb:value/>` | Observations supprimées : aucun triplet plutôt qu'un littéral vide | pop 30, espérance de vie 34, PIB 2 510, R&D 11 451 |
| Namespace XML `wb:` | Retiré, structure `<data><obs>…</obs></data>`. RMLMapper accepte `/wb:data/wb:data`, mais un itérateur sans préfixe sur le XML brut renvoie **0 triplet sans erreur** : on simplifie | — |
| 4 fichiers indicateurs | Fusionnés dans `wb_clean.xml` → un seul triples map | 41 527 observations |

Contrôle : les 82 pays cités côté Nobel (naissance ou affiliation) ont tous des observations côté
Banque mondiale.

**Pourquoi prétraiter plutôt que transformer dans le mapping ?** Le cours présente quatre façons de
transformer une valeur source (« USA » → `ex:country/USA`) : table de correspondance en SQL, création
d'IRI propres reliées ensuite par `owl:sameAs`, fonctions FnO, ou prétraitement. Nos sources sont des
fichiers et non une base SQL ; FnO n'a pas de fonction « nom de pays → ISO3 » et la table d'overrides
devrait de toute façon être écrite. Le prétraitement Python garde la table visible (`country_iso3.csv`),
testable, et laisse des mappings RML simples.

## 4. Modélisation RDF

### Vocabulaires

| Préfixe | Usage | Justification |
|---|---|---|
| `schema:` (schema.org) | `Person`, `Organization`, `Country`, `name`, `gender`, `birthDate`, `deathDate`, `affiliation`, `location` | Vocabulaire généraliste le plus réutilisé (LOV), couvre personnes, organisations et lieux |
| `qb:` (RDF Data Cube, W3C) | `qb:Observation` | Standard W3C pour les statistiques : une observation = un pays + une année + un indicateur + une valeur |
| `sdmx-dimension:` / `sdmx-measure:` | `refArea`, `refPeriod`, `obsValue` | Dimensions et mesure standard utilisées avec Data Cube |
| `owl:sameAs` | Lauréats et pays → Wikidata | Relie le graphe au Linked Open Data |
| `ex:` (`http://example.org/nobel/`) | `NobelAward`, `received`, `year`, `category`, `portion`, `birthCountry`, `birthYear`… | `schema:award` n'accepte qu'un **texte** : impossible d'y attacher année, discipline, part et affiliation |

### Stratégie d'IRI (base `http://example.org/nobel/`)

| Ressource | IRI | Construite à partir de |
|---|---|---|
| Lauréat | `ex:laureate/{id}` | id Nobel |
| Prix | `ex:award/{année}-{catégorie}-{idLauréat}` | unique (vérifié, 0 doublon) |
| Catégorie | `ex:category/{slug}` | catégorie normalisée |
| Organisation | `ex:org/{slug(nom+ville)}` | nom et ville |
| **Pays** | `ex:country/{ISO3}` | **les deux sources : clé de jointure** |
| Indicateur | `ex:indicator/{code}` | code Banque mondiale |
| Observation | `ex:obs/{ISO3}/{code}/{année}` | les 3 dimensions : sans l'année ou l'indicateur, des valeurs différentes fusionneraient dans un même nœud |

### Choix

- **Le prix est un nœud** (`ex:NobelAward`) et non une propriété du lauréat : 5 lauréats ont deux prix,
  chacun avec sa propre année, discipline, part et affiliation (Curie : physique 1903, part ¼, sans
  affiliation ; chimie 1911, part 1, Sorbonne).
- Lien prix ↔ lauréat dans les deux sens (`ex:received` / `ex:laureate`), pour des requêtes plus simples.
- **Années en `xsd:integer`** partout. Testé dans Corese : la comparaison de `xsd:gYear` fonctionne, et
  Corese joint même `"1993"^^xsd:gYear` avec `1993`, mais c'est non standard (Jena ou GraphDB ne le
  feraient pas). L'entier est portable et permet `?annee >= 1960` et `?deces - ?naissance`.
- `refPeriod` devrait être une IRI de période ; on garde un entier pour joindre directement avec
  `ex:year` (simplification assumée). Pas de `qb:DataSet` ni de `qb:DataStructureDefinition` : inutiles
  pour nos questions.

### Exemple de RDF généré (extrait de `rdf/nobel.ttl` et `rdf/wb.ttl`)

```turtle
ex:laureate/6 a schema:Person ;
    schema:name "Marie Curie" ; schema:gender "female" ;
    schema:birthDate "1867-11-07"^^xsd:date ; ex:birthYear 1867 ; ex:deathYear 1934 ;
    ex:birthCountry ex:country/POL ;
    ex:received ex:award/1903-physics-6 , ex:award/1911-chemistry-6 ;
    owl:sameAs wd:Q7186 .

ex:award/1911-chemistry-6 a ex:NobelAward ;
    ex:year 1911 ; ex:category ex:category/chemistry ; ex:portion 1.0 ;
    ex:laureate ex:laureate/6 ;
    schema:affiliation ex:org/sorbonne-university-paris .

ex:org/sorbonne-university-paris a schema:Organization ;
    schema:name "Sorbonne University" ; ex:city "Paris" ;
    schema:location ex:country/FRA .                          # ← IRI produite par le mapping Nobel

ex:obs/FRA/SP.POP.TOTL/1960 a qb:Observation ;
    sdmx-dimension:refArea ex:country/FRA ;                   # ← même IRI produite par le mapping WB
    sdmx-dimension:refPeriod 1960 ;
    ex:indicator ex:indicator/SP.POP.TOTL ;
    sdmx-measure:obsValue 47412964.0 .
```

(Les préfixes de cet extrait sont simplifiés pour la lecture : en Turtle et en SPARQL, un nom préfixé
ne peut pas contenir `/`.) L'exemple cible écrit à la main avant les mappings est dans
`rapport/exemple_cible.ttl` (Mandela + Curie + 2 observations, 76 triplets). Sur l'échantillon
`data/sample/` (3 lauréats, 10 observations), les mappings produisent les 76 triplets attendus, et aucun
triplet en trop sur ces ressources.

## 5. Mappings RML

Deux fichiers, un par source : `mappings/nobel-mapping.ttl` (JSONPath, 7 triples maps) et
`mappings/wb-mapping.ttl` (XPath, 3 triples maps).

**Exemple JSON** (lauréat) :

```turtle
<#LaureateMap>
  rml:logicalSource [
    rml:source "../data/clean/laureates.json" ;
    rml:referenceFormulation ql:JSONPath ;
    rml:iterator "$[*]"                                   # un document par lauréat
  ] ;
  rr:subjectMap [ rr:template "http://example.org/nobel/laureate/{id}" ; rr:class schema:Person ] ;
  rr:predicateObjectMap [ rr:predicate schema:name ;
                          rr:objectMap [ rml:reference "name" ] ] ;            # référence → littéral
  rr:predicateObjectMap [ rr:predicate ex:birthYear ;
                          rr:objectMap [ rml:reference "birthYear" ; rr:datatype xsd:integer ] ] ;
  rr:predicateObjectMap [ rr:predicate ex:birthCountry ;                       # template → IRI
                          rr:objectMap [ rr:template "http://example.org/nobel/country/{birthCountryIso3}" ] ] .
```

**Exemple XML** (observation) :

```turtle
<#ObservationMap>
  rml:logicalSource [
    rml:source "../data/clean/wb_clean.xml" ;
    rml:referenceFormulation ql:XPath ;
    rml:iterator "/data/obs"
  ] ;
  rr:subjectMap [ rr:template "http://example.org/nobel/obs/{countryiso3code}/{indicator/@id}/{date}" ;
                  rr:class qb:Observation ] ;
  rr:predicateObjectMap [ rr:predicate sdmx-dimension:refArea ;
                          rr:objectMap [ rr:template "http://example.org/nobel/country/{countryiso3code}" ] ] ;
  rr:predicateObjectMap [ rr:predicate sdmx-dimension:refPeriod ;
                          rr:objectMap [ rml:reference "date" ; rr:datatype xsd:integer ] ] ;
  rr:predicateObjectMap [ rr:predicate sdmx-measure:obsValue ;
                          rr:objectMap [ rml:reference "value" ; rr:datatype xsd:decimal ] ] .
```

**Liens sans `rr:joinCondition`.** Le cours présente deux façons de relier des sources : dupliquer le
template d'IRI, ou utiliser `rr:parentTriplesMap` avec `rr:joinCondition`. Nous dupliquons le template
`ex:country/{…}`. La limite citée en cours (« ne marche que si la clé est présente des deux côtés ») ne
s'applique pas ici, puisque le prétraitement met l'ISO3 dans les deux sources. De plus, une
`joinCondition` entre un fichier JSON et un fichier XML de 41 527 observations ferait faire à RMLMapper
une jointure en mémoire coûteuse, pour produire exactement les mêmes IRI. Le même principe relie les
triples maps de la source Nobel entre eux (`ex:award/{awardKey}` dans `AwardMap`, `ReceivedMap` et
`AffiliationMap`).

**Pièges rencontrés avec RMLMapper 8.1** : les IRI relatives `<#LaureateMap>` sont refusées (« Not a
valid (absolute) IRI ») et il faut un `@base` ; `rml:source` se résout par rapport au fichier de mapping
et non au dossier courant ; un champ absent du JSON ne produit simplement pas de triplet.

**Exécution** :

```
java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle   # ~4 s
java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl    -o rdf/wb.ttl    -s turtle   # ~8 s
```

| Graphe | Triplets |
|---|---|
| `rdf/nobel.ttl` | 19 049 |
| `rdf/wb.ttl` | 208 077 |
| Union chargée dans Corese | 226 962 : 164 triplets sont produits par les deux mappings (le type `schema:Country` et le `schema:name` des 82 pays communs) et ne sont comptés qu'une fois |

Instances (`queries/sanity.rq`) : 41 527 `qb:Observation`, 1 005 `ex:NobelAward`, 1 000 `schema:Person`,
383 `schema:Organization`, 217 `schema:Country`, 6 `ex:Category`, 4 `ex:Indicator`. Contrôles : 0 IRI
contenant `{`, un espace ou `None`, 0 littéral vide.

## 6. Questions de compétence

Les trois questions croisent les deux sources et parcourent des parties différentes du graphe :

| | Chemin dans le graphe | Indicateur |
|---|---|---|
| Q1 | personne → pays de naissance ; personne → prix (année, discipline) | population **l'année du prix** |
| Q10 | personne → pays de naissance ; prix → affiliation → organisation → pays | R&D (moyenne 1996-2023) |
| Q19 | personne (années de naissance et de décès) → pays de naissance | espérance de vie |

Les captures viennent de Corese GUI 5.0.1 ; les mêmes requêtes donnent les mêmes résultats avec
Corese-Command 4.6.2 (`run.ps1`). Chaque requête a été vérifiée indépendamment, en Python directement sur les JSON nettoyés : Q1 donne
9 prix scientifiques pour la Suisse depuis 1960, Q10 donne 142 lauréats pour les États-Unis, comme
dans Corese.

Deux contraintes de Corese-Command 4.6 nous ont obligés à adapter les requêtes :
1. un nom préfixé ne peut pas contenir `/` : `ex:category/physics` (écrit ainsi dans l'esquisse du
   sujet) provoque une erreur de syntaxe. On déclare `cat:` et `ind:` ;
2. `HAVING (...) ORDER BY ...`, pourtant l'ordre standard en SPARQL 1.1, est refusé. On filtre
   l'agrégat dans une sous-requête suivie d'un `FILTER`, ce qui reste portable.

### Q1. Quels pays ont le plus de prix Nobel scientifiques par million d'habitants depuis 1960 ?

**Intérêt** : le classement brut par nombre de prix est dominé par les grands pays (171 prix pour les
États-Unis). Rapporter au nombre d'habitants demande la population de la Banque mondiale **pour l'année
de chaque prix** : la jointure se fait sur le pays **et** sur l'année.

```sparql
SELECT * WHERE {
  {
    SELECT ?pays (COUNT(?award) AS ?nbPrix) (SUM(?portion) AS ?nbPondere)
           (ROUND(AVG(?pop)) AS ?popMoyenne)
           (COUNT(?award) * 1000000 / AVG(?pop) AS ?prixParMillion)
    WHERE {
      ?laureate ex:birthCountry ?country ; ex:received ?award .
      ?award ex:year ?year ; ex:category ?cat ; ex:portion ?portion .
      VALUES ?cat { cat:physics cat:chemistry cat:medicine }
      FILTER (?year >= 1960)
      ?obs sdmx-dimension:refArea ?country ;
           ex:indicator ind:SP.POP.TOTL ;
           sdmx-dimension:refPeriod ?year ;          # population l'année du prix
           sdmx-measure:obsValue ?pop .
      ?country schema:name ?pays .
    }
    GROUP BY ?pays
  }
  FILTER (?nbPrix >= 3)
}
ORDER BY DESC(?prixParMillion)
LIMIT 10
```

| pays | nbPrix | nbPondere | popMoyenne | prixParMillion |
|---|---|---|---|---|
| Switzerland | 9 | 3.92 | 7 343 328 | 1.23 |
| Norway | 5 | 2.25 | 4 379 854 | 1.14 |
| Sweden | 9 | 3.92 | 8 726 152 | 1.03 |
| Austria | 7 | 2.67 | 7 973 160 | 0.88 |
| United Kingdom | 48 | 19.75 | 59 549 895 | 0.81 |
| Hungary | 7 | 4.67 | 10 016 902 | 0.70 |
| United States | 171 | 76.00 | 263 219 034 | 0.65 |
| Denmark | 3 | 1.17 | 5 415 963 | 0.55 |
| Israel | 4 | 2.00 | 7 529 975 | 0.53 |
| Australia | 8 | 3.42 | 15 819 573 | 0.51 |

![Q1 dans Corese](../screenshots/q1.png)

**Lecture** : la Suisse, la Norvège et la Suède dépassent un prix scientifique par million d'habitants ;
les États-Unis, premiers en nombre, ne sont que 7ᵉˢ. `prixParMillion` = nombre de prix ÷ population
moyenne des années de prix. `nbPondere` (somme des parts) montre que les prix sont souvent partagés
(9 prix suisses = 3,9 prix entiers). Le seuil de 3 prix écarte les très petits pays, où un seul prix
donne un ratio très élevé.
**Limite** : la population s'arrête en 2023, donc les 22 prix scientifiques de 2024 à 2026 ne trouvent
pas d'observation et sortent de la jointure.

### Q10. Quels pays « attirent » le plus de lauréats nés ailleurs, et quelle est leur dépense en R&D ?

**Intérêt** : c'est la question qui traverse le plus de graphe (personne → pays de naissance, et
prix → affiliation → organisation → pays d'accueil), puis elle relie le pays d'accueil à la R&D.
Elle teste l'hypothèse « fuite des cerveaux vers les pays qui investissent ».

```sparql
SELECT ?paysAccueil (COUNT(DISTINCT ?laureate) AS ?laureatsVenusDAilleurs)
       (SAMPLE(?rd) AS ?rdMoyenne)
WHERE {
  ?laureate ex:birthCountry ?birth ; ex:received ?award .
  ?award schema:affiliation ?org .
  ?org schema:location ?host .
  FILTER (?host != ?birth)
  ?host schema:name ?paysAccueil .
  OPTIONAL {
    SELECT ?host (ROUND(AVG(?v) * 100) / 100 AS ?rd) WHERE {
      ?o sdmx-dimension:refArea ?host ;
         ex:indicator ind:GB.XPD.RSDV.GD.ZS ;
         sdmx-measure:obsValue ?v .
    } GROUP BY ?host
  }
}
GROUP BY ?paysAccueil
ORDER BY DESC(?laureatsVenusDAilleurs)
LIMIT 10
```

| paysAccueil | lauréats venus d'ailleurs | R&D moyenne (% PIB, 1996-2023) |
|---|---|---|
| United States | 142 | 2.79 |
| United Kingdom | 31 | 1.95 |
| Germany | 26 | 2.66 |
| Switzerland | 13 | 2.85 |
| France | 11 | 2.17 |
| Canada | 6 | 1.82 |
| Sweden | 4 | 3.38 |
| Denmark | 3 | 2.65 |
| Israel | 3 | 4.26 |
| Russian Federation | 3 | 1.07 |

![Q10 dans Corese](../screenshots/q10.png)

**Lecture** : 247 des 759 lauréats dont on connaît le pays de naissance et le pays d'affiliation ont
été récompensés dans un autre pays que leur pays natal ; 142 (57 %) l'ont été aux États-Unis. Les
pays qui attirent sont tous des pays à forte R&D (≥ 1,8 % du PIB, sauf la Russie), mais le lien n'est
pas monotone : Israël (4,26 %) et la Suède (3,38 %) dépensent plus que les États-Unis et en attirent
très peu. L'intensité de R&D (en % du PIB) ne suffit donc pas à expliquer le classement ; la dépense
en valeur absolue, liée à la taille de l'économie, est une piste que nos indicateurs ne mesurent pas
directement.
**Choix** : moyenne 1996-2023 plutôt que l'année du prix, parce que la R&D n'existe qu'à partir de 1996
et a beaucoup de trous (2 437 observations pour 156 pays). `OPTIONAL` garde un pays d'accueil sans
donnée de R&D au lieu de l'éliminer silencieusement. `COUNT(DISTINCT ...)` évite de compter deux fois
un lauréat qui a plusieurs affiliations.

### Q19. Les lauréats vivent-ils plus longtemps que l'espérance de vie de leur pays de naissance ?

**Intérêt** : cette question utilise une autre partie du graphe : les années de naissance et de décès
des personnes, plutôt que les prix et les affiliations. Elle compare un calcul côté Nobel (âge au décès)
à un indicateur côté Banque mondiale.

```sparql
SELECT * WHERE {
  {
    SELECT ?pays (COUNT(?laureate) AS ?nbDecedes)
           (ROUND(AVG(?age) * 10) / 10 AS ?ageMoyenDeces)
           (ROUND(SAMPLE(?ev) * 10) / 10 AS ?esperanceVie1960)
           (ROUND((AVG(?age) - SAMPLE(?ev)) * 10) / 10 AS ?ecart)
    WHERE {
      ?laureate a schema:Person ; ex:birthYear ?by ; ex:deathYear ?dy ; ex:birthCountry ?country .
      BIND (?dy - ?by AS ?age)
      ?obs sdmx-dimension:refArea ?country ;
           ex:indicator ind:SP.DYN.LE00.IN ;
           sdmx-dimension:refPeriod 1960 ;
           sdmx-measure:obsValue ?ev .
      ?country schema:name ?pays .
    }
    GROUP BY ?pays
  }
  FILTER (?nbDecedes >= 5)
}
ORDER BY DESC(?ecart)
```

24 pays ont au moins 5 lauréats décédés. Extrait :

| pays | décédés | âge moyen au décès | espérance de vie 1960 | écart |
|---|---|---|---|---|
| China | 7 | 88.6 | 33.4 | 55.2 |
| India | 5 | 79.4 | 45.6 | 33.8 |
| South Africa | 7 | 85.7 | 52.6 | 33.1 |
| Japan | 13 | 83.8 | 67.7 | 16.2 |
| United States | 181 | 83.4 | 69.8 | 13.6 |
| United Kingdom | 86 | 81.9 | 71.1 | 10.8 |
| Germany | 65 | 79.6 | 69.1 | 10.6 |
| France | 48 | 79.2 | 69.9 | 9.3 |
| Sweden | 27 | 78.4 | 73.0 | 5.4 |

![Q19 dans Corese](../screenshots/q19.png)

**Lecture** : dans les 24 pays, les lauréats décédés ont vécu plus longtemps que l'espérance de vie de
1960 (de +5,4 ans en Suède à +55 ans en Chine).
**Choix de l'année 1960** : c'est la première année disponible. Aucun des 697 lauréats décédés n'est né
en 1960 ou après, donc une jointure sur l'année de naissance ne donnerait rien. La moitié d'entre eux
sont nés entre 1881 et 1922 (médiane : 1905), quand l'espérance de vie était plus basse qu'en 1960 :
comparer à 1960 est donc plutôt favorable au pays.
**Limite importante (biais de survie)** : l'espérance de vie *à la naissance* inclut la mortalité
infantile. Or un lauréat a, par définition, survécu jusqu'à l'âge adulte et jusqu'à son prix. L'écart
est donc gonflé, surtout là où la mortalité infantile était forte (Chine, Inde). Il faudrait une
espérance de vie à 40 ou 60 ans, que l'API Indicateurs ne fournit pas.

## 7. Approche LLM : question en langage naturel → SPARQL

**Prototype** (`scripts/llm_sparql.py`) : le script construit le prompt, récupère la requête du LLM
(bloc ```` ```sparql ````), l'exécute avec Corese-Command sur `rdf/nobel.ttl` + `rdf/wb.ttl`, puis
compare le résultat à celui de notre requête de référence (`queries/qN.rq`). Deux modes :
- **API** : appel direct à l'API Anthropic (`ANTHROPIC_API_KEY`), tout est automatique ;
- **copier-coller** (`--prepare` / `--evaluate`) : le script écrit les prompts dans `llm/manual/`, on les
  colle dans un chat, on recolle les réponses, et le script les exécute et les évalue.

Les résultats ci-dessous viennent du mode copier-coller avec **ChatGPT (GPT-4o)**, une **nouvelle
conversation par essai** pour que le modèle ne voie pas ses essais précédents. Prompts, réponses brutes,
requêtes générées et résultats sont conservés dans `llm/manual/` et `llm/runs/`.

**Prompt** (`llm/prompt.txt`, `llm/schema.md`, `llm/examples.md`) :
- la consigne : une seule requête SPARQL, exécutée par Corese, sans explication ;
- les préfixes exacts ;
- le schéma : classes, propriétés, modèles d'IRI, types des littéraux (années en entier, valeurs en
  décimal), liste des catégories et des 4 codes d'indicateurs avec leurs périodes de couverture ;
- les contraintes de Corese trouvées à la section 6 (`/` interdit dans un nom préfixé ; `HAVING` suivi
  de `ORDER BY` refusé) et l'absence d'observations avant 1960 ;
- trois exemples question → requête, **différents des questions testées** : agrégat sur prix et
  catégories, jointure prix → affiliation → pays → indicateur la même année, et `FILTER NOT EXISTS`.
  Ils ont été exécutés dans Corese avant d'être mis dans le prompt.

Les questions envoyées (`llm/questions.json`) sont les questions de compétence de la section 6, avec
leurs précisions (pays de naissance, population l'année du prix, seuil de 3 prix…). Sans ces précisions,
un résultat différent de la référence ne serait pas une erreur du LLM mais une autre lecture de la
question.

**Configurations comparées** (pour mesurer ce qu'apporte chaque partie du prompt) :

| Config | Contenu du prompt |
|---|---|
| zero-shot | consigne seule |
| schema | + préfixes, schéma, contraintes Corese |
| schema+ex | + 3 exemples |
| schema+ex+fix | + une seconde tentative si Corese renvoie une erreur ou 0 ligne : le message de Corese est renvoyé au LLM dans la même conversation |

**Évaluation automatique** (`llm/resultats_auto.md`) :
1. la requête est-elle acceptée par Corese ?
2. **rappel** : part des pays de la référence présents dans le résultat ;
3. **lignes justes** : part des lignes de la référence retrouvées avec toutes leurs valeurs (tolérance
   de 0,06 ou 0,5 %, car la référence arrondit et le LLM pas forcément) ;
4. résultat identique (toutes les lignes justes, même nombre de lignes) et même classement.

Chaque requête a ensuite été relue pour identifier la cause de l'erreur.

### Résultats

| | zero-shot | schema | schema+ex | schema+ex+fix |
|---|---|---|---|---|
| **Q1** | ✗ erreur Corese | ⚠ s'exécute, **faux** (rappel 0,2 ; 0 ligne juste) | ✗ erreur Corese | ⚠ s'exécute, **faux** (bonne valeur pour la Suisse et la Norvège, mais lignes dupliquées : 2 pays sur 10) |
| **Q10** | ⚠ s'exécute, résultat vide | ✅ **identique** | ⚠ s'exécute, **faux** (bons pays, comptes à 0) | ⚠ idem (aucune erreur → pas de correction) |
| **Q19** | ✗ erreur Corese | ✗ erreur Corese | ✅ **identique** | ✅ identique |

Bilan : sur les 9 premiers essais, 2 sont justes (Q10 schema, Q19 schema+ex) ; avec le schéma et les
exemples, 1 question sur 3 est juste du premier coup. La seconde tentative ne s'est déclenchée qu'une fois
(Q1) : elle a corrigé l'erreur de syntaxe, mais pas le résultat.

**Erreurs observées, par cause** (requêtes dans `llm/runs/`) :

| Essai | Ce que fait la requête | Cause |
|---|---|---|
| Q1, Q10, Q19 zero-shot | Invente un vocabulaire : `nobel:bornIn`, `nobel:laureateAward`, `wb:population`, `dbo:country`… | Sans schéma, le LLM ne peut pas deviner nos IRI. Q10 s'exécute mais ne trouve aucun triplet et renvoie une ligne vide : **un vocabulaire inventé ne provoque pas d'erreur**, seulement un résultat vide |
| Q1, Q19 zero-shot | `HAVING (...)` puis `ORDER BY` | Syntaxe SPARQL 1.1 correcte, refusée par Corese 4.6 : le LLM ne connaît pas cette contrainte |
| Q1 schema | La population est jointe sur `?year`, une variable qui n'existe que dans la sous-requête | **Portée des variables** : à l'extérieur, `?year` est une nouvelle variable, donc chaque pays est joint avec toutes ses années de population (Israël apparaît 6 fois dans le top 10, la Suisse 4 fois) |
| Q1 schema+ex | Utilise `a qb:Observation` sans déclarer le préfixe `qb:` | Les préfixes déclarés sont exactement ceux du **2ᵉ exemple**, qui n'utilise pas `qb:`, et non la liste complète du schéma : le LLM a recopié l'exemple le plus proche |
| Q19 schema | `GROUP BY ?pays FILTER(COUNT(?laureate) >= 5)` | Vraisemblablement **notre propre consigne** mal appliquée (« filtrer un agrégat avec une sous-requête puis FILTER ») : `FILTER` à la place de `HAVING`, ce qui est invalide. Sans cette consigne (zero-shot), le LLM avait écrit `HAVING` |
| Q1 schema+ex+fix | Corrige le préfixe en n'utilisant plus `qb:`. Calcule Σ(prix de l'année ÷ population de l'année), une définition différente de la nôtre (prix ÷ population moyenne) mais défendable : 1,243 contre 1,226 pour la Suisse, même ordre. Une troisième sous-requête renvoie une ligne par (pays, année) et n'est jamais regroupée | Le message d'erreur suffit à corriger la **syntaxe**, mais le LLM réécrit toute la requête et introduit un nouveau problème de **regroupement** : la Suisse apparaît 8 fois dans le top 10 |
| Q10 schema+ex | La sous-requête calcule le bon compte, mais la requête extérieure le recalcule avec `COUNT(DISTINCT ?l)`, où `?l` n'est plus visible | **Portée des variables** encore : les 10 bons pays et la bonne R&D, mais tous les comptes valent 0. **Erreur silencieuse** : la requête « a l'air juste » |

### Ce qui marche
- **Le schéma est indispensable** : sans lui, aucune requête utile ; avec lui, le LLM utilise les bonnes
  classes, propriétés et IRI (`cat:physics`, `ind:GB.XPD.RSDV.GD.ZS`, `refPeriod` en entier).
- Les **jointures directes entre les deux sources** par l'IRI du pays sont bien comprises (Q10 schema,
  Q19 schema+ex), y compris la jointure à année fixe (`refPeriod 1960`).
- Q19 schema+ex reproduit exactement notre référence : même année, même seuil, même écart.

### Ce qui ne marche pas, et pourquoi
1. **Les sous-requêtes, la portée des variables et les regroupements** sont la principale source
   d'erreur (Q1 schema, Q1 schema+ex+fix, Q10 schema+ex). Le LLM a la bonne idée (agréger dans une sous-requête puis joindre), mais réutilise
   ensuite des variables qui ne sont plus visibles. Aucun de nos exemples ne montrait ce motif.
2. **Les particularités du moteur** (Corese refuse `HAVING` + `ORDER BY`) font échouer des requêtes
   correctes en SPARQL standard. Les décrire dans le prompt aide, mais la description elle-même a induit
   une nouvelle erreur (Q19 schema).
3. **Le LLM imite les exemples à la lettre**, jusqu'à leur liste de préfixes (Q1 schema+ex).
4. **Les erreurs silencieuses sont les plus dangereuses** : un vocabulaire inventé (Q10 zero-shot) ou une
   variable hors de portée (Q10 schema+ex) donnent une requête acceptée par Corese et un résultat faux
   mais plausible. La correction de Q1 montre la même chose : une fois l'erreur de syntaxe réglée,
   rien ne signale au LLM que son top 10 ne contient que 2 pays. Notre boucle de correction ne se déclenche que sur une erreur ou un résultat vide :
   elle ne peut rien contre ce cas. Sans requête de référence, un utilisateur ne s'en apercevrait pas.
5. **Variabilité** : Q10 est juste avec le schéma seul mais fausse avec les exemples. Avec un seul essai
   par configuration, on ne peut pas conclure qu'une configuration est meilleure pour une question donnée.

### Améliorations possibles
- **Exemples ciblés** : ajouter un exemple avec une sous-requête agrégée suivie d'une jointure, et
  déclarer tous les préfixes dans chaque exemple.
- **Une validation plus riche que « erreur ou vide »** : vérifier que chaque propriété utilisée existe dans
  le graphe et que les comptes ne valent pas tous 0, puis renvoyer ces anomalies au LLM comme une erreur.
- **Montrer quelques lignes du résultat au LLM** pour qu'il juge s'il est plausible.
- **Répéter chaque essai** (3 à 5 fois) pour mesurer un taux de réussite plutôt qu'un seul résultat.
- **Comparer plusieurs modèles**, par exemple avec le mode API.

## 8. Discussion

### LLM

Le LLM n'est utile que si on lui donne le schéma du graphe : sans lui, il devine des IRI, et ses requêtes
échouent ou, pire, renvoient un résultat vide sans erreur. Avec le schéma et des exemples, il écrit des
requêtes correctes pour les jointures directes entre les deux sources, mais se trompe sur les
sous-requêtes et la portée des variables. Les fautes les plus graves sont celles que le moteur accepte :
une requête qui s'exécute n'est pas une requête juste. Ce qui compte est donc la méthode autour du
modèle : un schéma précis, des exemples qui couvrent les motifs difficiles, et une vérification du
résultat, pas seulement de la syntaxe.

### Limites de l'analyse

- **Périodes** : les indicateurs commencent en 1960 (1996 pour la R&D) alors que les prix remontent à
  1901 ; la population s'arrête en 2023 alors que les prix vont jusqu'en 2026. Chaque question doit
  donc choisir une période ou une moyenne (Q1 : année du prix ≥ 1960 ; Q10 : moyenne 1996-2023 ;
  Q19 : 1960).
- **Corrélation ≠ causalité** : même si les pays d'accueil dépensent beaucoup en R&D (Q10), on ne peut
  pas conclure que la R&D cause les prix. La richesse, la taille, la langue et le prestige des
  universités jouent en même temps. Et un Nobel récompense souvent un travail fait 20 à 30 ans plus tôt
  que l'année du prix.
- **Pays de naissance vs pays d'affiliation** : Q1 compte les prix par pays de naissance. Compter par
  pays d'affiliation donnerait un autre classement, puisque 247 lauréats ont changé de pays.
- **Frontières actuelles** : `countryNow` attribue Marie Curie à la Pologne et les lauréats nés dans
  l'Empire austro-hongrois à des pays qui n'existaient pas à leur naissance.
- **Biais de survie** dans Q19 (voir plus haut).
- **Couverture** : 4 lauréats sans pays joignable (dont Taiwan) ; 239 prix sans affiliation (surtout
  Littérature et Paix), invisibles dans Q10.

### Améliorations du graphe

- Utiliser une vraie dimension temporelle (`refPeriod` en IRI de période) et ajouter un
  `qb:DataSet` / `qb:DataStructureDefinition` pour un cube Data Cube complet.
- Remplacer la table `OVERRIDES` par Wikidata (propriété P298 = code ISO3), puisque `owl:sameAs` vers
  Wikidata est déjà présent.
- Ajouter des indicateurs (chercheurs par million d'habitants, dépense d'éducation) pour d'autres
  questions.
