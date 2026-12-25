-- À exécuter une seule fois dans le SQL Editor de Databricks, avec ton compte administrateur.
-- Remplace <APPLICATION_ID> par l'Application Id du service principal github-cicd (garde les accents graves).

CREATE SCHEMA IF NOT EXISTS workspace.agent_factory_dev COMMENT 'Audits des agents en développement';
CREATE SCHEMA IF NOT EXISTS workspace.agent_factory_prod COMMENT 'Registre des agents en production';

GRANT USE CATALOG ON CATALOG workspace TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA workspace.agent_factory_dev TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA workspace.agent_factory_prod TO `<APPLICATION_ID>`;
