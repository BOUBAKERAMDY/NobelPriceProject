# Projet RML : Prix Nobel × Banque mondiale — Plan d'action détaillé

> Objectif : intégrer l'API Nobel (JSON) et l'API Banque mondiale (XML) en un seul graphe RDF via RML, l'interroger en SPARQL (3 questions de compétence), puis tester un LLM qui génère le SPARQL.
> **Échéance : 30/11** (dernière séance de TP + test écrit). Aujourd'hui : 23/11 → 7 jours.

---

## Planning conseillé

| Jour | Étapes |
|------|--------|
| Lun 23/11 | Étape 0, 1, 2 (installation + téléchargement + exploration) |
| Mar 24/11 | Étape 3 (prétraitement Python) |
| Mer 25/11 | Étape 4, 5 (modélisation + mappings RML) |
| Jeu 26/11 | Étape 6, 7 (génération RDF + Corese + 3 requêtes SPARQL) |
| Ven 27/11 | Étape 8 (prototype LLM) |
| Sam 28/11 | Étape 9 (rapport) |
| Dim 29/11 | Étape 10 (zip, relecture, révision du test écrit) |

---

## Étape 0 — Préparer l'environnement

### 0.1 Arborescence du projet
- [x] Créer la structure :
  ```
  ProjetRML/
  ├── data/
  │   ├── raw/          # réponses brutes des API (jamais modifiées)
  │   └── clean/        # sorties du prétraitement (entrées de RML)
  ├── scripts/          # download.py, preprocess.py, llm_sparql.py
  ├── mappings/         # nobel-mapping.ttl, wb-mapping.ttl
  ├── rdf/              # nobel.ttl, wb.ttl, graphe.ttl
  ├── queries/          # q1.rq, q2.rq, q3.rq
  ├── llm/              # prompt.txt, résultats générés
  ├── screenshots/      # captures des résultats Corese
  └── rapport/
  ```
- [x] `git init` (utile pour revenir en arrière, et pour montrer le travail).

### 0.2 Java + RMLMapper
- [x] Vérifier Java : `java -version` → il faut **Java ≥ 21** pour RMLMapper 8.1.0.
- [x] Si besoin : `brew install openjdk@21` (puis suivre les instructions `brew` pour le PATH).
- [x] Télécharger `rmlmapper-8.1.0-r*-all.jar` depuis les releases GitHub de `RMLio/rmlmapper-java`, le placer dans `ProjetRML/tools/rmlmapper.jar`.
- [x] Tester : `java -jar tools/rmlmapper.jar --help`.
- [ ] *Alternative Docker* : `docker pull rmlio/rmlmapper-java`.

### 0.3 Corese
- [x] Télécharger **Corese-GUI** (le plus simple pour les captures d'écran) ou **Corese-Command** / **Corese-Server** depuis le site Corese (Inria).
- [x] Lancer Corese-GUI, vérifier qu'on peut charger un `.ttl` et lancer une requête `SELECT * WHERE { ?s ?p ?o } LIMIT 10`.
- [ ] (Pour l'étape 8) noter comment lancer **Corese-Server** pour avoir un endpoint SPARQL HTTP (le LLM devra y envoyer ses requêtes).

### 0.4 Python
- [x] `python3 -m venv .venv && source .venv/bin/activate`
- [x] `pip install requests lxml pandas` (+ plus tard le SDK du LLM choisi).

---

## Étape 1 — Télécharger les données brutes (`scripts/download.py`)

### 1.1 Source A : Nobel (JSON)
- [x] Télécharger `https://api.nobelprize.org/2.1/laureates?limit=1000` → `data/raw/laureates.json`.
- [x] Vérifier que `meta.count` ≤ 1000 ; sinon paginer avec `offset`.
- [x] (Optionnel) `https://api.nobelprize.org/2.1/nobelPrizes?limit=1000` → `data/raw/nobelPrizes.json`.

### 1.2 Source B : Banque mondiale (XML)
Télécharger **uniquement les indicateurs nécessaires au trio de questions** :

| Fichier | Indicateur | Utilisé par |
|---------|------------|-------------|
| `population.xml` | `SP.POP.TOTL` | Q1 |
| `rd.xml` | `GB.XPD.RSDV.GD.ZS` | Q10 (Q2) |
| `lifeexp.xml` | `SP.DYN.LE00.IN` | Q19 |
| `gdp.xml` (optionnel) | `NY.GDP.PCAP.CD` | questions bonus |

- [x] URL type : `https://api.worldbank.org/v2/country/all/indicator/<CODE>?date=1960:2023&per_page=20000`
- [x] **Ne pas oublier `per_page=20000`** (sinon seulement 50 lignes par défaut).
- [x] Vérifier dans l’en-tête XML que `pages="1"` (tout est dans une page).
- [x] Télécharger aussi la liste des pays : `https://api.worldbank.org/v2/country?per_page=400` → `data/raw/countries.xml` (sert à la table nom → ISO3 et au filtrage des agrégats).

### 1.3 Contrôle
- [x] Ouvrir chaque fichier, vérifier qu'il n'est pas vide / pas un message d'erreur.
- [x] Noter dans un fichier `notes.md` la date de téléchargement (à citer dans le rapport).

---

## Étape 2 — Explorer les données (avant d'écrire une ligne de mapping)

### 2.1 Nobel
- [x] Ouvrir le lauréat 555 (Mandela) et **un lauréat scientifique** (ex. Marie Curie, id 6) pour voir `affiliations`.
- [x] Repérer les chemins exacts :
  - `id`, `knownName.en`, `gender`, `birth.date`, `death.date`
  - `birth.place.countryNow.en`, `birth.place.countryNow.sameAs`
  - `wikidata.id`
  - `nobelPrizes[].awardYear`, `.category.en`, `.portion`, `.motivation.en`
  - `nobelPrizes[].affiliations[].name.en`, `.countryNow.en`
- [x] Compter : nb de lauréats, nb d'organisations (pas de `birth` → `orgName` au lieu de `knownName`), nb sans pays de naissance, nb de prix sans affiliation.
- [x] Lister toutes les valeurs distinctes de `category.en` (attendu : Physics, Chemistry, Physiology or Medicine, Literature, Peace, Economic Sciences).
- [x] Lister toutes les valeurs distinctes de `countryNow.en` (naissance + affiliations) → on en aura besoin pour la table ISO3.
- [x] Vérifier le format des dates (certaines sont du type `1918-00-00` → mois/jour inconnus !).

### 2.2 Banque mondiale
- [x] Ouvrir `population.xml`, repérer la structure d'une observation :
  ```xml
  <wb:data>
    <wb:indicator id="SP.POP.TOTL">Population, total</wb:indicator>
    <wb:country id="ZA">South Africa</wb:country>
    <wb:countryiso3code>ZAF</wb:countryiso3code>
    <wb:date>1993</wb:date>
    <wb:value>...</wb:value>
    ...
  </wb:data>
  ```
- [x] Repérer le **namespace `wb:`** (URI exacte dans la racine du XML).
- [x] Repérer les `<wb:value/>` vides.
- [x] Repérer les agrégats (World, Euro area, High income…) : dans `countries.xml` ils ont `<wb:region id="NA">Aggregates</wb:region>`.
- [x] Vérifier la première année réelle de données R&D (le doc dit ~1996).

### 2.3 Décisions à noter
- [x] Noter tous les problèmes trouvés dans `notes.md` → ce sera la section « Prétraitement » du rapport.

---

## Étape 3 — Prétraitement (`scripts/preprocess.py`)

### 3.1 Table de correspondance pays → ISO3
- [x] Construire un dict `nom → ISO3` depuis `countries.xml` (en excluant les agrégats).
- [x] Ajouter un dict `OVERRIDES` pour les noms qui ne matchent pas (exemples probables : `USA`, `the Netherlands`, `Russia`, `Czech Republic`, `South Korea`, `Iran`, `Egypt`, `Slovakia`, `Venezuela`, `Faroe Islands`…). Méthode :
  1. faire tourner le matching,
  2. afficher la liste des noms **non trouvés**,
  3. les ajouter un par un dans `OVERRIDES`,
  4. recommencer jusqu'à 0 non trouvé (ou justifier les restants).
- [ ] *Alternative / vérification* (non nécessaire) : utiliser `countryNow.sameAs` (Wikidata) + propriété **P298** (code ISO alpha-3).
- [x] Sauvegarder la table finale dans `data/clean/country_iso3.csv` (à mettre dans le zip, c'est une preuve du travail).

### 3.2 Aplatir et nettoyer les lauréats
- [x] Garder **uniquement les personnes** (ignorer les organisations ; justifier dans le rapport).
- [x] Produire `data/clean/laureates.json` — une entrée par lauréat :
  `id, name, gender, birthDate, deathDate, birthCountryIso3, birthCountryWikidata, wikidataId`
- [x] Produire `data/clean/awards.json` — **une entrée par prix** (aplatissement du `nobelPrizes[]`) :
  `laureateId, year, category (normalisée), portion (décimal), motivation, awardKey`
- [x] Produire `data/clean/affiliations.json` — une entrée par (prix, affiliation) :
  `awardKey, orgName, orgKey (slug), orgCountryIso3`
- [x] Normaliser les catégories en slug : `physics`, `chemistry`, `medicine`, `literature`, `peace`, `economics`.
- [x] Convertir `portion` : `"1/2"` → `0.5`, `"1/3"` → `0.333…`, `"1"` → `1.0`.
- [x] Nettoyer les dates : `1918-00-00` → garder seulement l'année ou mettre `null` (décider et justifier).
- [x] Créer une clé d'organisation propre (slug sans espaces/accents) : `ex:org/{orgKey}`.
- [x] Supprimer / ne pas écrire les champs vides (RML ne doit pas générer de triplet vide).

> 💡 Garder le format **JSON** en sortie (pas CSV) : le rapport montrera ainsi une source JSON (JSONPath) et une source XML (XPath).

### 3.3 Nettoyer la Banque mondiale
- [x] Pour chaque XML d'indicateur :
  - [x] supprimer les observations des **agrégats** (ISO3 absent de la liste des vrais pays),
  - [x] supprimer les observations à **valeur vide**,
  - [x] supprimer les observations sans `countryiso3code`.
- [x] **Tester tôt le namespace** : faire un mini-mapping XPath sur le XML brut. Si RMLMapper ne trouve rien → retirer le namespace `wb:` pendant le prétraitement.
- [x] Écrire `data/clean/population.xml`, `rd.xml`, `lifeexp.xml` (même structure, sans namespace si nécessaire).
  - *Option* : fusionner tous les indicateurs en un seul `wb_clean.xml` → un seul triples map.

### 3.4 Contrôles et statistiques (pour le rapport)
- [x] Afficher : nb de lauréats gardés / retirés, nb de pays non matchés, nb d'observations supprimées (agrégats, vides).
- [x] Vérifier qu'au moins 95 % des lauréats ont un ISO3 de naissance.
- [x] Vérifier que les ISO3 côté Nobel existent bien côté Banque mondiale (sinon la jointure échouera).

---

## Étape 4 — Modélisation RDF (sur papier d'abord)

### 4.1 Vocabulaires (préfixes)
- [x] `ex:` = `http://example.org/nobel/`
- [x] `schema:` = `https://schema.org/` (Person, Organization, Country, name, birthDate, deathDate, gender, affiliation, location)
- [x] `qb:` = `http://purl.org/linked-data/cube#` (Observation)
- [x] `sdmx-dimension:` (refArea, refPeriod), `sdmx-measure:` (obsValue)
- [x] `owl:sameAs` → Wikidata (`http://www.wikidata.org/entity/Q…`)
- [x] `xsd:` pour les types
- [x] Chercher sur LOV si un vocabulaire existe pour « prix/award » (ex. `schema:award` est une propriété texte → justifier pourquoi on crée `ex:NobelAward`).

### 4.2 Stratégie d'IRI
| Ressource | IRI | Source |
|-----------|-----|--------|
| Lauréat | `ex:laureate/{id}` | Nobel |
| Prix | `ex:award/{year}-{category}-{id}` | Nobel |
| Catégorie | `ex:category/{slug}` | Nobel |
| Organisation | `ex:org/{orgKey}` | Nobel |
| Pays | `ex:country/{iso3}` | **les deux** (clé de jointure) |
| Indicateur | `ex:indicator/{code}` | Banque mondiale |
| Observation | `ex:obs/{iso3}/{code}/{year}` | Banque mondiale |

### 4.3 Écrire l'exemple RDF cible à la main
- [x] Écrire `rapport/exemple_cible.ttl` pour Mandela (555) **et** Marie Curie (6) (2 prix, affiliations, pays différents) + 1 observation.
- [x] Le valider syntaxiquement (le charger dans Corese).

### 4.4 Décisions à justifier dans le rapport
- [x] Prix = nœud séparé (un lauréat peut en avoir plusieurs, chacun avec année/discipline/affiliation).
- [x] Observations en RDF Data Cube (standard W3C pour les statistiques).
- [x] **Années** : stocker l'année en `xsd:integer` (ou en double : `xsd:gYear` + `xsd:integer`). Les comparaisons `>=` sur `xsd:gYear` ne marchent pas dans tous les moteurs SPARQL → **le tester dans Corese**.
- [x] Même type pour l'année des prix **et** des observations, sinon la jointure « même année » échoue.
- [x] Valeurs en `xsd:decimal` (ou `xsd:double`).

---

## Étape 5 — Écrire les mappings RML

### 5.1 `mappings/nobel-mapping.ttl` (JSONPath)
- [x] Déclarer les préfixes (`rr:`, `rml:`, `ql:`, + vocabulaires).
- [x] **TriplesMap Laureate** :
  - `rml:source "data/clean/laureates.json"`, `rml:referenceFormulation ql:JSONPath`, `rml:iterator "$[*]"`
  - sujet `ex:laureate/{id}`, classe `schema:Person`
  - `schema:name`, `schema:gender`, `schema:birthDate` (xsd:date), `schema:deathDate`
  - `ex:birthCountry` → `ex:country/{birthCountryIso3}`
  - `owl:sameAs` → `http://www.wikidata.org/entity/{wikidataId}`
- [x] **TriplesMap Award** (source `awards.json`) :
  - sujet `ex:award/{awardKey}`, classe `ex:NobelAward`
  - `ex:year` (typé), `ex:category` → `ex:category/{category}`, `ex:portion` (xsd:decimal), `ex:motivation`
  - lien inverse : sujet `ex:laureate/{laureateId}` → `ex:received` → `ex:award/{awardKey}` (soit dans un triples map séparé, soit via un template sur le sujet du lauréat)
- [x] **TriplesMap Affiliation** (source `affiliations.json`) :
  - `ex:award/{awardKey}` `schema:affiliation` `ex:org/{orgKey}`
  - `ex:org/{orgKey}` a `schema:Organization` ; `schema:name` ; `schema:location` → `ex:country/{orgCountryIso3}`
- [x] **TriplesMap Country (côté Nobel)** : `ex:country/{iso3}` a `schema:Country` ; `owl:sameAs` Wikidata ; `schema:name`.

### 5.2 `mappings/wb-mapping.ttl` (XPath)
- [x] `rml:referenceFormulation ql:XPath`, `rml:iterator "/data/data"` (adapter selon la structure nettoyée).
- [x] sujet `ex:obs/{countryiso3code}/{indicator/@id}/{date}`, classe `qb:Observation`
- [x] `sdmx-dimension:refArea` → `ex:country/{countryiso3code}`
- [x] `sdmx-dimension:refPeriod` → `{date}` (même type que les années des prix)
- [x] `ex:indicator` → `ex:indicator/{indicator/@id}`
- [x] `sdmx-measure:obsValue` → `{value}` en `xsd:decimal`
- [x] **TriplesMap Indicator** : `ex:indicator/{code}` `rdfs:label` "Population, total".
- [x] **TriplesMap Country (côté WB)** : `ex:country/{countryiso3code}` a `schema:Country` ; `schema:name`.

### 5.3 Tester petit avant de tester gros
- [x] Créer `data/sample/` avec 3 lauréats et 10 observations.
- [x] Faire tourner les mappings sur l'échantillon, vérifier chaque triplet à la main.
- [x] Comparer avec `exemple_cible.ttl` de l'étape 4.3.
- [x] Seulement ensuite → passer sur les données complètes.

---

## Étape 6 — Générer le RDF

- [ ] Lancer RMLMapper (les chemins `rml:source` sont relatifs au dossier courant) :
  ```bash
  java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle
  java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl    -o rdf/wb.ttl    -s turtle
  ```
  *Docker :* `docker run --rm -v "$(pwd)":/data rmlio/rmlmapper-java -m /data/mappings/nobel-mapping.ttl -o /data/rdf/nobel.ttl -s turtle` (adapter les chemins `rml:source` à `/data/...`).
- [ ] Fusionner : soit `-m` deux fois dans une seule commande, soit `cat rdf/nobel.ttl rdf/wb.ttl > rdf/graphe.ttl` (OK en N-Triples ; en Turtle, préférer charger les 2 fichiers séparément dans Corese).
- [ ] Contrôles :
  - [ ] nb de triplets (`wc -l` en N-Triples),
  - [ ] aucune IRI contenant `{`, `null`, espace ou `%20` inattendu,
  - [ ] aucun littéral vide `""`,
  - [ ] grep `ex:country/FRA` dans **les deux** fichiers → la jointure existe.

---

## Étape 7 — Corese + 3 questions de compétence

### 7.1 Charger le graphe
- [ ] Ouvrir Corese-GUI → charger `rdf/nobel.ttl` + `rdf/wb.ttl`.
- [ ] Requêtes de sanity check (à garder pour le rapport) :
  - [ ] nombre de triplets total,
  - [ ] nombre d'instances par classe : `SELECT ?c (COUNT(?s) AS ?n) WHERE { ?s a ?c } GROUP BY ?c`,
  - [ ] **test de jointure** : nombre de pays qui ont à la fois un lauréat et une observation.

### 7.2 Q1 — Nobel scientifiques par million d'habitants (`queries/q1.rq`)
- [ ] Partir de l'esquisse du PDF.
- [ ] Remplacer les IRI de catégories par celles réellement générées.
- [ ] Vérifier le filtre d'année (gYear vs integer, cf. 4.4).
- [ ] Attention : choisir **une** année de population (ex. 2020) ou la moyenne → justifier.
- [ ] Vérifier un résultat à la main (ex. Suède ou Suisse).
- [ ] 📸 Capture d'écran → `screenshots/q1.png`.

### 7.3 Q10 — Pays qui attirent les lauréats nés ailleurs + R&D (`queries/q10.rq`)
- [ ] Chemin : lauréat → `ex:birthCountry` ?b ; lauréat → `ex:received` → prix → `schema:affiliation` → org → `schema:location` ?a ; `FILTER(?a != ?b)`.
- [ ] `GROUP BY ?a`, `COUNT(DISTINCT ?laureate)`.
- [ ] Joindre l'observation R&D de ?a (moyenne `AVG` sur 1996-2023, ou l'année du prix si ≥ 1996).
- [ ] Gérer les pays sans R&D (`OPTIONAL`) → justifier.
- [ ] 📸 `screenshots/q10.png`.

### 7.4 Q19 — Longévité vs espérance de vie (`queries/q19.rq`)
- [ ] Lauréats avec `schema:birthDate` **et** `schema:deathDate` → âge au décès (`YEAR(?d) - YEAR(?b)`).
- [ ] Joindre l'espérance de vie (`SP.DYN.LE00.IN`) du pays de naissance (année de naissance si ≥ 1960, sinon 1960 / moyenne → justifier).
- [ ] Calculer l'écart moyen par pays.
- [ ] 📸 `screenshots/q19.png`.

> Le prof veut des questions qui « couvrent différentes parties du graphe » : Q1 (personne → prix → pays + population), Q10 (affiliation → pays + R&D), Q19 (dates → pays + espérance de vie). Q2 du PDF peut remplacer Q19 si elle pose trop de problèmes.

### 7.5 Pour chaque requête, noter
- [ ] La question en français, la requête, le résultat, le nb de lignes, le temps d'exécution, et 1–2 phrases d'interprétation (corrélation ≠ causalité !).

---

## Étape 8 — Prototype LLM : question → SPARQL (`scripts/llm_sparql.py`)

### 8.1 Choisir le LLM
- [ ] Un modèle via API (Claude, GPT…) ou en local (Ollama). Noter le nom exact et la version du modèle (pour le rapport).

### 8.2 Construire le prompt (`llm/prompt.txt`)
- [ ] Les préfixes exacts.
- [ ] Le **schéma du graphe** : classes, propriétés, patrons d'IRI, types des littéraux (années, valeurs), liste des catégories, liste des codes d'indicateurs.
- [ ] 1 à 3 exemples (question → SPARQL) **différents** des 3 questions de test (sinon c'est de la triche).
- [ ] Consigne : « réponds uniquement par la requête SPARQL ».

### 8.3 Script
- [ ] Entrée : une question en langage naturel.
- [ ] Appel au LLM → extraction de la requête (retirer les balises ```sparql).
- [ ] Envoi à l'endpoint Corese-Server (HTTP) → récupération des résultats.
- [ ] Sauvegarde dans `llm/q1_generated.rq`, `llm/q1_results.json`, etc.

### 8.4 Expérimentations (pour la discussion)
- [ ] Tester les 3 questions **sans** schéma (zero-shot) → noter les erreurs.
- [ ] Tester **avec** schéma.
- [ ] Tester **avec** schéma + exemples.
- [ ] (Bonus) boucle de correction : si Corese renvoie une erreur, la renvoyer au LLM et réessayer 1 fois.
- [ ] Pour chaque essai, remplir un tableau :

| Question | Config | Syntaxe valide ? | Résultats = référence ? | Type d'erreur |
|----------|--------|------------------|-------------------------|---------------|
| Q1 | zero-shot | | | |
| Q1 | + schéma | | | |
| … | | | | |

- [ ] Types d'erreurs à surveiller : préfixes inventés, propriétés inventées, mauvais patron d'IRI de catégorie, comparaison d'années mal typée, oubli du `GROUP BY`, division entière, mauvaise année de jointure.

---

## Étape 9 — Rapport (« No GenAI fluff! »)

Sections et contenu attendu :

- [ ] **1. Scénario** : la question « La recherche se paie-t-elle en prix Nobel ? », pourquoi 2 sources sont nécessaires.
- [ ] **2. Sources** : URL exactes, format (JSON / XML), date de téléchargement, volume (nb lauréats, nb observations).
- [ ] **3. Prétraitement** : chaque problème + solution + chiffres (pays non matchés, agrégats retirés, valeurs vides, dates `-00-00`, organisations exclues, namespace XML).
- [ ] **4. Modélisation** : schéma du graphe (diagramme), vocabulaires et justification, stratégie d'IRI, extrait du RDF généré, **explication de la jointure par `ex:country/{iso3}`**.
- [ ] **5. Mappings RML** : extraits commentés (un triples map JSON, un XML).
- [ ] **6. Questions de compétence** : pour chacune → question, requête, capture, interprétation.
- [ ] **7. Approche LLM** : modèle, prompt, configurations testées, tableau des résultats.
- [ ] **8. Discussion** : ce qui marche, ce qui ne marche pas, pourquoi ; limites (années 1960/1996 vs 1901, corrélation ≠ causalité, un Nobel récompense un travail fait 20–30 ans plus tôt, frontières actuelles `countryNow`).
- [ ] Style : phrases factuelles, chiffres, pas de remplissage.

---

## Étape 10 — Rendu final

- [ ] Vérifier que tout se relance depuis zéro :
  ```bash
  python scripts/download.py && python scripts/preprocess.py
  java -jar tools/rmlmapper.jar -m mappings/nobel-mapping.ttl -o rdf/nobel.ttl -s turtle
  java -jar tools/rmlmapper.jar -m mappings/wb-mapping.ttl -o rdf/wb.ttl -s turtle
  ```
- [ ] Écrire un `README.md` court : prérequis, commandes dans l'ordre, structure des dossiers.
- [ ] Contenu du zip : `mappings/`, `rdf/`, `scripts/`, `queries/`, `llm/`, `data/clean/` (+ `country_iso3.csv`), `screenshots/`, `README.md`. Ne **pas** inclure `.venv/` ni le jar RMLMapper ; `data/raw/` seulement si la taille est raisonnable.
- [ ] Rapport en PDF à côté du zip.
- [ ] Ne pas laisser de clé API dans le code (utiliser une variable d'environnement).

---

## Révision pour le test écrit (30/11)

- [ ] Savoir expliquer : data lifting, triplet, IRI vs littéral, ontologie/vocabulaire.
- [ ] RML : `rml:logicalSource`, `rml:source`, `rml:referenceFormulation` (`ql:JSONPath`, `ql:XPath`, `ql:CSV`), `rml:iterator`, `rr:subjectMap`, `rr:template`, `rr:predicateObjectMap`, `rml:reference`, `rr:datatype`, `rr:parentTriplesMap` / `rr:joinCondition`.
- [ ] Écrire un petit mapping RML à la main sans regarder.
- [ ] SPARQL : `SELECT`, `FILTER`, `OPTIONAL`, `GROUP BY`, `COUNT/AVG/SAMPLE`, `ORDER BY`, `LIMIT`, typage des littéraux.
- [ ] Savoir justifier les choix de ce projet (prix = nœud, Data Cube, IRI pays = clé de jointure).
