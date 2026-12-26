-- À exécuter une seule fois dans le SQL Editor de Databricks, avec ton compte administrateur.
-- Avant : créer dans Catalog Explorer, avec Default Storage, les catalogues
--   agent_factory_dev, agent_factory_test et agent_factory_prod.
-- Remplace <APPLICATION_ID> par l'Application Id du service principal github-cicd (garde les accents graves).

CREATE SCHEMA IF NOT EXISTS agent_factory_dev.gouvernance COMMENT 'Essais manuels';
CREATE SCHEMA IF NOT EXISTS agent_factory_test.gouvernance COMMENT 'Audits des agents avant production';
CREATE SCHEMA IF NOT EXISTS agent_factory_prod.gouvernance COMMENT 'Registre des agents en production';

-- Ton compte personnel lit les preuves, mais n'y écrit pas. Remplace <TON_COURRIEL>.
GRANT SELECT ON SCHEMA agent_factory_test.gouvernance TO `<TON_COURRIEL>`;
GRANT SELECT ON SCHEMA agent_factory_prod.gouvernance TO `<TON_COURRIEL>`;

-- Le compte de service n'a volontairement aucun droit sur dev.
GRANT USE CATALOG ON CATALOG agent_factory_test TO `<APPLICATION_ID>`;
GRANT USE CATALOG ON CATALOG agent_factory_prod TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_test.gouvernance TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_prod.gouvernance TO `<APPLICATION_ID>`;
