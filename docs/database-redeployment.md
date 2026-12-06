# SEC-0025 — Politique de redéploiement BDD

## Conteneur persistant : démarrer n'est pas provisionner

`make db-up` (donc `make fresh`) réutilise uniquement `cavote-db` avec l'ID
immuable qualifié dans `config/database-qualification.json`. Aucun `docker run`,
pull, remplacement ou redémarrage d'un conteneur actif. Un conteneur absent,
une image différente ou une configuration invalide bloque avant tout démarrage.

Configuration explicite, sans modifier le script :

```sh
CAVOTE_DB_IMAGE_ID='sha256:<64 caractères hexadécimaux minuscules>' \
CAVOTE_DB_QUALIFICATION='/chemin/vers/le/rapport-validé.json' make db-up
```

L'ID doit correspondre à l'ancre revue du dépôt, **et** le rapport doit avoir
exactement son SHA-256 et son `image_after`. Un ID bien formé, un rapport
auto-déclaré ou une variable d'environnement ne constituent jamais une
qualification. Sans surcharge, l'ancre revue reste le défaut. Ce mécanisme
ne rend pas arbitrairement portable l'image locale : un autre poste nécessite
une qualification puis une revue de l'ancre (ID + empreinte du rapport), pas
une modification du code ni une liste d'images autorisées sans preuves.
L'ID local n'est pas un digest de manifeste téléchargeable.

Pour requalifier : conserver les preuves de paquets corrigés, moteur,
extensions, collations, compatibilité des données et restauration de sauvegarde ;
faire approuver l'ancre avec ces preuves avant tout provisionnement séparé.
Conserver image précédente et sauvegardes. Le rapport référencé par l'ancre
est une preuve d'exploitation, disponible auprès de l'exploitant.

## CI : bases vierges uniquement

Les trois workflows BDD utilisent :

```
postgis/postgis@sha256:5c1b02c6b5e08d0ee5b05b07c0be45d82b4e7b6c7c8510709a443e094a9016e9
```

Qualification du manifeste Linux amd64 et des couches : PostgreSQL 16.16,
PostGIS 3.7.0, `libdb5.3t64=5.3.28+dfsg2-9`.
L'image publique ne fournit ni `postgis_tiger_geocoder` ni `address_standardizer` ;
la production utilise notamment tiger_geocoder. **La CI ne prouve donc pas la
compatibilité de ces extensions ni celle d'un volume existant** ; aucune
substitution de l'image persistante par l'image CI n'est autorisée.

À chaque alerte sécurité ou revue mensuelle, l'exploitant vérifie le digest :
qualifier manifeste/couches/paquets et extensions, mettre à jour ensemble les
workflows et leur test, puis obtenir les résultats de migrations et intégration
sur le SHA revu avant approbation. Aucun fallback vers un tag mutable.

`ci.yml` valide notamment les migrations sur base neuve. `integration.yml`
peut être lancé sur la branche de PR : pipeline et exports restent sur le runner.
`data-release.yml` **publie réellement sur R2 et purge le CDN** : ne pas le
lancer pour une revue. Le job migrations de CI vérifie son même digest et sa
même commande Alembic ; l'intégration vérifie le pipeline/export commun, pas
les tuiles ni la publication. Ne pas présenter ces contrôles comme un succès
du workflow de publication. Les statuts CI Android sont indépendants.

## Exploitation séparée

La politique, les preuves et la configuration effective sont suivies dans
Outline — **Projet Hermès** (`9e170442-a00a-4780-82c6-67e63f4a4b44`),
source canonique d'exploitation. Le compose historique reste hors de cette PR :
son correctif nécessite une revue dédiée, la préservation des surcharges,
ports et volumes, et une validation `docker compose config` sans `up`.
**Cette PR ne clôt pas SEC-0025 et ne déploie rien.**

Tests isolés : `python3 -m unittest tests.test_db_redeployment -v`.
Tous leurs appels Docker sont simulés ; ne pas tester avec `make db-up` réel.
