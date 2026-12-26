-- À exécuter une seule fois dans le SQL Editor, avec ton compte administrateur, avant de livrer la version 2.0.
-- Remplace <APPLICATION_ID> par l'Application Id du service principal github-cicd (garde les accents graves).
-- Ces ventes sont fictives. La table elle-même est créée par la chaîne.

CREATE SCHEMA IF NOT EXISTS agent_factory_test.ventes COMMENT 'Ventes fictives de l''agent analyste';
CREATE SCHEMA IF NOT EXISTS agent_factory_prod.ventes COMMENT 'Ventes fictives de l''agent analyste';
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_test.ventes TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_prod.ventes TO `<APPLICATION_ID>`;

-- Permet d'entrer dans le catalogue, sans rien y lire. La lecture de la table est donnée au portail seul, par la chaîne.
GRANT USE CATALOG ON CATALOG agent_factory_prod TO `account users`;
GRANT USE SCHEMA ON SCHEMA agent_factory_prod.ventes TO `account users`;
