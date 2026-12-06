# SEC-0025 — Redéploiement de la base Cavote

## Deux contextes, deux qualifications distinctes

**Ne pas remplacer l'image de production par l'image CI.** PostgreSQL reste en
version majeure 16. Aucune migration, restauration, modification d'extension ou
recréation de volume n'est effectuée par ce correctif.

### Base persistante du VPS

`make db-up` réutilise exclusivement le conteneur `cavote-db` dont l'identité
immuable a été qualifiée :

```
sha256:2a2c6a2c6a94c08d857db8d878bece0b1167e5c71c2bef4395994c39d9403070
```

Il s'agit d'un **ID d'image local**, pas d'un digest de manifeste téléchargeable.
Le garde-fou refuse toute autre image, même si le conteneur existe ; si celui-ci
est absent ou si Docker échoue, il ne crée jamais de remplacement. Un conteneur
déjà actif n'est pas redémarré. Un conteneur arrêté et qualifié peut être démarré.

Conséquence volontaire : `make fresh` / `make db-up` ne provisionnent plus de
base depuis zéro sur un poste neuf. En cas de refus, demander une qualification
et un provisionnement explicites à l'exploitant ; ne pas réintroduire le vieux
fallback ni contourner le contrôle par un tag mutable. Une nouvelle image locale
nécessite une revue de l'identité dans `scripts/db_up.py` et de ses tests après
qualification des paquets, extensions, collations et données. L'image actuelle
et les sauvegardes nécessaires doivent être conservées.

Qualification locale existante (2026-12-04), conservée hors dépôt dans
`/home/hermes/maintenance/securite-20261204/` : PostgreSQL 16.16,
PostGIS 3.7.0, topology 3.7.0, tiger_geocoder 2025.2, fuzzystrmatch 1.2 ;
`libdb5.3t64=5.3.28+dfsg2-9`. Les preuves sont `cavote-qualification.json`,
`cavote-final-tests.json` et `cavote-db/target.compose.json`.

### CI : bases éphémères vierges uniquement

Les trois workflows BDD utilisent un manifeste public Linux amd64 :

```
postgis/postgis@sha256:5c1b02c6b5e08d0ee5b05b07c0be45d82b4e7b6c7c8510709a443e094a9016e9
```

Qualification registre du 2026-12-06 : manifeste et toutes ses couches téléchargés
et SHA-256 vérifiés ; lecture du statut dpkg final :

| Paquet | Version installée |
|---|---|
| libdb5.3t64 | 5.3.28+dfsg2-9 |
| postgresql-16 | 16.16-1.pgdg13+1 |
| postgresql-16-postgis-3 | 3.7.0+dfsg-2.pgdg13+1 |

Le digest reste téléchargeable sans image privée du VPS. Pas de fallback vers
un tag si le registre est inaccessible. La CI migrations valide l'initialisation
et les migrations sur une base neuve ; les workflows nocturne/manuel gardent
leurs tests de pipeline. La qualification des paquets n'est pas à elle seule une
preuve de réussite de ces workflows : lire leurs résultats sur le SHA de la PR.

L'image publique 3.7 ne fournit plus `postgis_tiger_geocoder` ni
`address_standardizer`. Elle **ne convient donc pas au remplacement direct de
la production**, qui possède tiger_geocoder. Le changement de glibc interdit
aussi toute substitution aveugle sur un ancien volume.

Sources : [tracker Debian CVE-2019-8457](https://security-tracker.debian.org/tracker/CVE-2019-8457),
[documentation Docker PostGIS](https://github.com/postgis/docker-postgis).

## Source active historique : intégration opérationnelle séparée

Les labels de `cavote-db` désignent encore :

1. `/home/hermes/richard-cavotequoiici/docker-compose.yml` ;
2. `/home/hermes/backups/RevuSecu20261115-03-Cavote-20261115T1734Z/final-20261117T134011Z/cavote-release.yml` ;
3. `/home/hermes/maintenance/securite-20261204/cavote-db/target.compose.json`.

Le premier checkout est sur l'ancienne branche `ci/android-distribution`, commit
`d958dd6d2008347db95ae0ec4b80109f548fca34`, dont la branche distante n'existe plus.
Son compose a des modifications locales (localhost et volume externe) à préserver.
Le compose a été supprimé de `main` lors du retrait de l'API (#68).
Cette PR **ne réintroduit pas** ce compose supprimé et ne modifie aucun checkout
opérationnel. La surcharge actuelle épingle déjà l'image saine ; le compose de
base historique garde un risque si utilisé sans ses surcharges.

Avant clôture SEC-0025, Boss doit faire relire puis intégrer séparément le diff
candidat du compose de base historique : remplacer uniquement l'image par l'ID
local qualifié complet et ajouter `pull_policy: never`, conserver ports et
volumes, vérifier la résolution avec les surcharges existantes **sans `up`**.
La PR seule ne ferme pas ce chemin historique. Les checkouts
`projects/cavotequoiici` et `projects/cavotequoiici-euro` sont distincts et ne sont
pas modifiés ; aucune preuve ne permet d'intégrer silencieusement leur copie dans
la configuration compose effective de ce conteneur.

## Tests sans production

```
python3 -m unittest tests.test_db_redeployment -v
```

Tous les appels Docker de ces tests passent par un faux exécutable isolé.
La commande réelle `make db-up` ne doit pas servir de test sur la production.
