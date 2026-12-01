## Exemples (question -> requête)

Question : Combien de femmes ont reçu un prix Nobel, par discipline ?
```sparql
PREFIX ex:     <http://example.org/nobel/>
PREFIX schema: <https://schema.org/>
PREFIX rdfs:   <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?discipline (COUNT(DISTINCT ?l) AS ?nbFemmes) WHERE {
  ?l a schema:Person ; schema:gender "female" ; ex:received ?a .
  ?a ex:category ?c .
  ?c rdfs:label ?discipline .
}
GROUP BY ?discipline
ORDER BY DESC(?nbFemmes)
```

Question : Pour chaque prix de chimie depuis 2000, quel était le PIB par habitant du pays de l'organisation d'affiliation l'année du prix ?
```sparql
PREFIX ex:     <http://example.org/nobel/>
PREFIX cat:    <http://example.org/nobel/category/>
PREFIX ind:    <http://example.org/nobel/indicator/>
PREFIX schema: <https://schema.org/>
PREFIX sdmx-dimension: <http://purl.org/linked-data/sdmx/2009/dimension#>
PREFIX sdmx-measure:   <http://purl.org/linked-data/sdmx/2009/measure#>

SELECT ?nom ?annee ?pays ?pibParHab WHERE {
  ?a ex:category cat:chemistry ; ex:year ?annee ; ex:laureate ?l ; schema:affiliation ?org .
  FILTER (?annee >= 2000)
  ?l schema:name ?nom .
  ?org schema:location ?c .
  ?c schema:name ?pays .
  ?o sdmx-dimension:refArea ?c ;
     ex:indicator ind:NY.GDP.PCAP.CD ;
     sdmx-dimension:refPeriod ?annee ;
     sdmx-measure:obsValue ?pibParHab .
}
ORDER BY ?annee
```

Question : Quels pays de plus de 50 millions d'habitants en 2020 n'ont aucun lauréat né sur leur sol ?
```sparql
PREFIX ex:     <http://example.org/nobel/>
PREFIX ind:    <http://example.org/nobel/indicator/>
PREFIX schema: <https://schema.org/>
PREFIX sdmx-dimension: <http://purl.org/linked-data/sdmx/2009/dimension#>
PREFIX sdmx-measure:   <http://purl.org/linked-data/sdmx/2009/measure#>

SELECT ?pays ?population WHERE {
  ?o sdmx-dimension:refArea ?c ;
     ex:indicator ind:SP.POP.TOTL ;
     sdmx-dimension:refPeriod 2020 ;
     sdmx-measure:obsValue ?population .
  FILTER (?population > 50000000)
  ?c schema:name ?pays .
  FILTER NOT EXISTS { ?l ex:birthCountry ?c }
}
ORDER BY DESC(?population)
```
