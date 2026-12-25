-- Derniers audits
SELECT date, agent, version, verdict, risque, mesures, commit
FROM workspace.agent_factory_dev.audits ORDER BY date DESC;

-- Agents en production
SELECT date, agent, version, statut, responsable, risque, commit, declenche_par
FROM workspace.agent_factory_prod.registre_agents ORDER BY date DESC;
