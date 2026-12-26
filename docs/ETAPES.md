# Mise en route

L'ordre compte : l'approbation humaine doit exister **avant** le premier déploiement.

## 1. Pousser le code

Le workflow **Tests** se lance. Le workflow **Déploiement** est ignoré tant que l'étape 5 n'est pas faite.

## 2. Donner les droits dans Databricks

1. Dans **Catalog**, créer trois catalogues avec **Default Storage** : `agent_factory_dev`, `agent_factory_test` et `agent_factory_prod`.
2. Ouvrir **SQL Editor** et coller `sql/01_droits.sql`.
3. Remplacer `<APPLICATION_ID>` par l'Application Id de `github-cicd`, en gardant les accents graves, et `<TON_COURRIEL>` par ton adresse Databricks.
4. Exécuter, puis faire la même chose avec `sql/03_ventes.sql`.
5. **SQL Warehouses** > ton warehouse > **Permissions** : **All workspace users** doit avoir **Can use**. Le portail s'en sert pour l'agent analyste.

Le compte `github-cicd` ne doit pas avoir **Admin access**.

## 3. Exiger une approbation humaine dans GitHub

1. Dans le repo : **Settings** > **Environments** > **New environment**, nom exact : `production`.
2. Cocher **Required reviewers**, ajouter ton compte, puis enregistrer.

## 4. Ranger les secrets

1. Dans Databricks : **Settings** > **Identity and access** > **Service principals** > `github-cicd` > **Secrets** > **Generate secret**.
2. Dans GitHub : **Settings** > **Secrets and variables** > **Actions**, onglet **Secrets** :
   - `DATABRICKS_CLIENT_ID` : l'Application Id
   - `DATABRICKS_CLIENT_SECRET` : le secret généré

Ne mets jamais le secret dans un fichier, un message ou une capture.

## 5. Activer le déploiement

1. Même page, onglet **Variables** : créer `DATABRICKS_HOST` avec l'adresse du workspace, par exemple `https://dbc-xxxx.cloud.databricks.com`, sans rien après `.com`.
2. Onglet **Actions** > **Déploiement** > **Run workflow**.
3. Quand **Contrôle en test** a réussi, lire le rapport du job dans Databricks, puis approuver **Mise en service**.
4. Le portail apparaît dans **Compute** > **Apps** > `agent-bricks-agent-factory`. Cliquer sur **Clear filters** s'il ne s'affiche pas : c'est `github-cicd` qui l'a créé.

## 6. Voir les résultats

Exécuter `sql/02_consulter.sql` dans le SQL Editor.

## Faire la démonstration du blocage

La page **Agent refusé** du portail montre le témoin vulnérable, contrôlé à chaque livraison, et les attaques qui ont réussi contre lui.
