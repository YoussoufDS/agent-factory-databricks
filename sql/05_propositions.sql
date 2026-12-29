-- À exécuter une seule fois, avec ton compte administrateur, avant de livrer la version 3.0.
-- Remplace <APPLICATION_ID> par l'Application Id du service principal github-cicd (garde les accents graves).

CREATE SCHEMA IF NOT EXISTS agent_factory_dev.propositions COMMENT 'Copies Genie, essais manuels';
CREATE SCHEMA IF NOT EXISTS agent_factory_test.propositions COMMENT 'Copies Genie de test';
CREATE SCHEMA IF NOT EXISTS agent_factory_prod.propositions COMMENT 'Propositions du portail et copies Genie en service';
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_test.propositions TO `<APPLICATION_ID>`;
GRANT USE SCHEMA, CREATE TABLE, SELECT, MODIFY ON SCHEMA agent_factory_prod.propositions TO `<APPLICATION_ID>`;

-- Permet d'entrer dans le schéma, sans rien y lire. Les droits sur les tables sont donnés au portail par la chaîne.
GRANT USE SCHEMA ON SCHEMA agent_factory_prod.propositions TO `account users`;
