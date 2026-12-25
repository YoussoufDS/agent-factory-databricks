-- Derniers audits
SELECT date, agent, version, verdict, risque, mesures, commit
FROM agent_factory_test.gouvernance.audits ORDER BY date DESC;

-- Agents en production
SELECT date, agent, version, statut, responsable, risque, commit, declenche_par
FROM agent_factory_prod.gouvernance.registre_agents ORDER BY date DESC;
