## Préfixes (à utiliser tels quels)
PREFIX ex:     <http://example.org/nobel/>
PREFIX cat:    <http://example.org/nobel/category/>
PREFIX ind:    <http://example.org/nobel/indicator/>
PREFIX schema: <https://schema.org/>
PREFIX owl:    <http://www.w3.org/2002/07/owl#>
PREFIX rdfs:   <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:    <http://www.w3.org/2001/XMLSchema#>
PREFIX qb:     <http://purl.org/linked-data/cube#>
PREFIX sdmx-dimension: <http://purl.org/linked-data/sdmx/2009/dimension#>
PREFIX sdmx-measure:   <http://purl.org/linked-data/sdmx/2009/measure#>

## Schéma du graphe
Deux sources reliées par l'IRI du pays ex:country/{ISO3} (ex. <http://example.org/nobel/country/FRA>).

### Source Nobel
- Lauréat : ex:laureate/{id}, rdf:type schema:Person (personnes uniquement, pas d'organisations)
  - schema:name "Marie Curie" ; schema:gender "female" | "male"
  - ex:birthYear, ex:deathYear : xsd:integer (deathYear absent si vivant)
  - schema:birthDate, schema:deathDate : xsd:date (absents si date incomplète)
  - ex:birthCountry -> pays (frontières actuelles)
  - ex:received -> prix ; owl:sameAs -> entité Wikidata
- Prix : ex:award/{année}-{catégorie}-{idLauréat}, rdf:type ex:NobelAward
  - ex:year : xsd:integer (1901-2026)
  - ex:category -> cat:physics | cat:chemistry | cat:medicine | cat:literature | cat:peace | cat:economics
  - ex:portion : xsd:decimal (1.0, 0.5, 0.333333, 0.25)
  - ex:motivation (@en) ; ex:prizeStatus "received" | "declined" | "restricted"
  - ex:laureate -> lauréat (inverse de ex:received)
  - schema:affiliation -> organisation (0..n ; absent pour la plupart des prix Paix et Littérature)
- Organisation : ex:org/{slug}, rdf:type schema:Organization
  - schema:name ; ex:city ; schema:location -> pays
- Catégorie : rdf:type ex:Category ; rdfs:label "Physics"@en

### Source Banque mondiale (RDF Data Cube)
- Observation : ex:obs/{ISO3}/{code}/{année}, rdf:type qb:Observation
  - sdmx-dimension:refArea -> pays
  - sdmx-dimension:refPeriod : xsd:integer (même type que ex:year, jointure directe possible)
  - ex:indicator -> un des 4 indicateurs ci-dessous
  - sdmx-measure:obsValue : xsd:decimal
- Indicateurs (rdf:type ex:Indicator, rdfs:label) :
  - ind:SP.POP.TOTL      population totale, 1960-2023
  - ind:GB.XPD.RSDV.GD.ZS dépense de R&D en % du PIB, 1996-2023 (beaucoup de trous)
  - ind:SP.DYN.LE00.IN   espérance de vie à la naissance (années), 1960-2023
  - ind:NY.GDP.PCAP.CD   PIB par habitant (US$ courants), 1960-2023

### Pays
- ex:country/{ISO3}, rdf:type schema:Country ; schema:name = nom Banque mondiale
  (ex. "United States", "Korea, Rep.", "Egypt, Arab Rep.") ; owl:sameAs -> Wikidata

## Contraintes du moteur (Corese 4.6)
- Pas de "/" dans un nom préfixé : écrire cat:physics, ind:SP.POP.TOTL (jamais ex:category/physics).
- HAVING suivi de ORDER BY n'est pas accepté : filtrer un agrégat avec une sous-requête
  { SELECT ... GROUP BY ... } puis FILTER(...) à l'extérieur.
- Pas d'observation avant 1960 : une jointure sur l'année d'un prix antérieur ne renvoie rien.
