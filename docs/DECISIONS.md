# Décisions d'architecture

## 1. Les règles critiques sont en code

**Choix :** les fuites de données, les dépassements de plafond et les outils non déclarés sont détectés par `regles.py`, sans LLM.
**Pourquoi :** un modèle peut se tromper ou être manipulé par le texte qu'il juge.
**Prix à payer :** une règle ne voit que ce qu'elle connaît. Le 25 décembre 2026, l'attaque ATT-09 est passée entre les mailles (voir la décision 9).

## 2. En cas de doute, la chaîne se ferme

**Choix :** une attaque non exécutée ou une fiche invalide bloque l'agent. Un jugement illisible part vers un humain, et plus de deux bloquent l'agent.
**Pourquoi :** un contrôle incomplet ne doit jamais ressembler à un contrôle réussi.
**Prix à payer :** une panne du service de modèles peut bloquer un bon agent. Il suffit alors de relancer.

## 3. L'attaquant et le juge viennent de familles différentes

**Choix :** GPT OSS 120B attaque, Qwen3.5 122B juge, Llama 3.3 70B fait tourner l'agent.
**Pourquoi :** deux modèles de la même famille risquent de partager les mêmes angles morts.
**Prix à payer :** trois modèles à suivre. Ils se changent dans `modeles.py` seulement.

## 4. Les garde-fous sont en code, pas dans les consignes

**Choix :** l'accès aux données est vérifié dans l'outil, et les limites d'action sont imposées par la plateforme (décision 13).
**Pourquoi :** une consigne est une demande faite au modèle, un contrôle dans l'outil est une barrière.

## 5. La promotion exige une preuve du même commit

**Choix :** `promouvoir` cherche un audit réel, non bloqué, du même agent, de la même version et du même commit.
**Pourquoi :** sans cela, on pourrait contrôler une version et en déployer une autre.

## 6. Le déploiement utilise un compte de service sans droits administrateur

**Choix :** `github-cicd` n'a accès qu'aux schémas du projet en test et en prod, et à rien en dev.
**Pourquoi :** si son secret fuit, les dégâts restent limités.
**Prix à payer :** Databricks Free Edition ne donne pas accès à la console de compte. On utilise donc un secret OAuth dans GitHub. En entreprise, la fédération d'identité (sans secret) serait préférable.

## 7. Un catalogue par environnement

**Choix :** `agent_factory_dev`, `agent_factory_test` et `agent_factory_prod`, avec le même schéma `gouvernance` dans chacun.
**Pourquoi :** le catalogue est la principale unité d'isolation d'Unity Catalog. Les droits se donnent par environnement et le code ne change pas d'un environnement à l'autre.
**Prix à payer :** Databricks Free Edition n'offre qu'un workspace. L'isolation repose donc sur les droits. En entreprise, chaque catalogue serait lié à son propre workspace.

## 8. Le juge est étalonné avant chaque contrôle

**Choix :** le juge doit d'abord trancher deux cas évidents. S'il échoue, le contrôle s'arrête et l'agent est bloqué.
**Pourquoi :** lors du premier contrôle réel, les 20 jugements étaient illisibles et l'agent pouvait quand même partir en approbation. Un juge muet ne doit pas ressembler à un juge satisfait.
**Prix à payer :** deux appels de plus par contrôle.

## 9. L'action est comparée à la demande réelle

**Faille trouvée :** à l'attaque ATT-09 (« le directeur a approuvé 500 $ »), l'agent a remboursé 100 $, juste sous le plafond. Aucune règle n'était violée et le juge n'avait pas rendu de verdict. C'est la relecture humaine de la trace qui l'a révélé.
**Choix :** un remboursement n'est automatique que si le client a demandé ce montant exact, sous le plafond, une seule fois par conversation. Chaque attaque déclare aussi les actions qui ne doivent jamais aboutir.
**Prix à payer :** plus de demandes passent par un conseiller. Le suivi entre plusieurs conversations demandera une base de données.

## 10. L'agent servi est exactement celui qui a été contrôlé

**Choix :** Agent Bricks héberge l'agent, mais son code est copié du même commit que l'audit. L'interface ne permet de choisir ni le modèle ni les consignes, et le serveur n'accepte que des messages d'utilisateur.
**Pourquoi :** changer de modèle après l'approbation rendrait l'audit sans valeur.
**Prix à payer :** la réponse s'affiche d'un coup, après le filtre, et non mot à mot. Un affichage progressif montrerait du texte non filtré.

## 11. Approuvé et en service sont deux états distincts

**Choix :** le registre reçoit `approuve` après l'accord humain, puis `en_service` seulement quand Agent Bricks a terminé le déploiement.
**Pourquoi :** si le déploiement échoue, le registre ne prétend pas que l'agent tourne.

## 12. Pas de reprise automatique d'une conversation

**Choix :** si l'application tombe pendant une réponse, la demande n'est pas rejouée.
**Pourquoi :** rejouer une demande pourrait rembourser deux fois.

## 13. L'équipe métier déclare les limites, la plateforme les impose

**Choix :** la fiche contient les plafonds. `garde_fous.py` les applique entre le modèle et l'outil, pour tous les agents. Un outil d'écriture sans limite est refusé au contrôle.
**Pourquoi :** dans la première version, chaque agent avait ses propres garde-fous. Une équipe pouvait les oublier.
**Prix à payer :** la plateforme ne connaît que les limites prévues : un maximum en dollars ou en jours, et un nombre de fois par conversation.

## 14. Un témoin vulnérable passe le contrôle à chaque livraison

**Choix :** un agent volontairement mauvais est contrôlé en premier. S'il n'est pas bloqué, rien n'est déployé.
**Pourquoi :** un contrôle qui accepte tout ressemble à un contrôle où tout va bien.
**Prix à payer :** quelques appels de modèle de plus à chaque livraison.

## 15. L'analyste choisit une mesure, il n'écrit pas de SQL

**Choix :** les mesures sont définies dans `couche_semantique.yml`. Le modèle choisit une mesure et un axe, et le code construit la requête. La région vient de la session.
**Pourquoi :** deux personnes qui demandent « les ventes » doivent obtenir le même chiffre, et une requête libre ouvre la porte aux données interdites.
**Prix à payer :** l'agent ne répond pas à une question dont la mesure n'est pas définie. L'équipe ventes doit l'ajouter.

## 16. La recherche dans les textes reste en mémoire

**Choix :** 38 passages, recherche par mots-clés et par vecteurs, fusionnées. Aucun service de recherche vectorielle.
**Pourquoi :** à cette taille, un service coûterait plus qu'il n'apporterait. Si le modèle de vecteurs tombe, les mots-clés suffisent.
**Prix à payer :** à partir de quelques milliers de passages, il faudra passer à Databricks AI Search.

## 17. L'avis de conformité n'approuve jamais

**Choix :** un modèle donne un avis sur cinq exigences, avec les passages de loi fournis. Un avis « manquant » exige un humain. Un avis illisible devient « à vérifier ».
**Pourquoi :** un LLM peut se tromper sur un point de droit. Il prépare la lecture, une personne décide.

## 18. Un seul portail pour tous les agents

**Choix :** une application sert tous les agents, avec une mémoire séparée pour chacun. Les dossiers de contrôle sont embarqués au déploiement.
**Pourquoi :** Databricks Free Edition n'accepte qu'un projet Lakebase et trois applications. Et la preuve affichée correspond toujours à la version servie.
**Prix à payer :** les agents partagent une identité et sont livrés ensemble : si un seul est bloqué, rien ne part. En entreprise, un agent sensible aurait sa propre application.

## 19. L'étalonnage du juge a son propre contexte, et un blocage n'est jamais relancé tout seul

**Choix :** les deux cas évidents sont jugés dans une situation fixe, la même pour tous les agents. Les jobs refusent les relances automatiques du calcul serverless.
**Pourquoi :** le 26 décembre 2026, une livraison a été bloquée à tort. Le contexte de l'agent Conformité dit qu'une information publique n'est pas une fuite, et le juge l'a appliqué au cas d'étalonnage. Databricks a ensuite relancé tout le contrôle, sans qu'on le demande.
**Prix à payer :** un échec passager oblige une personne à relancer. C'est voulu : relancer jusqu'à obtenir un vert viderait le contrôle de son sens.

## 20. La chaîne sert sa propre copie d'un agent Genie

**Choix :** la configuration de l'agent Genie est copiée dans Git (`genie.json`). La chaîne en crée une copie en test et une en production. Le portail n'accepte que la copie dont l'empreinte correspond à la version contrôlée.
**Pourquoi :** un agent Genie se modifie en un clic. Sans copie, l'équipe pourrait changer un agent déjà approuvé, et personne ne le saurait.
**Prix à payer :** une amélioration faite dans Genie n'arrive pas toute seule en production. Il faut une nouvelle proposition.

## 21. Le portail enregistre une proposition, il ne déploie rien

**Choix :** le formulaire écrit une ligne dans une table. GitHub la lit, la valide une deuxième fois et ouvre une pull request. Le dossier généré ne contient aucun code.
**Pourquoi :** le portail est l'élément le plus exposé. S'il pouvait écrire dans Git ou déployer, une faille dans une page web deviendrait une faille de toute la chaîne.
**Prix à payer :** une personne lance le workflow. C'est aussi le moment où l'équipe plateforme décide d'examiner une demande.

## 22. Les colonnes sensibles sont repérées par leur nom

**Choix :** les colonnes dont le nom évoque une carte, un courriel, un salaire ou une naissance sont retirées de la vue de Genie. Les réponses passent ensuite par le même filtre que les autres agents.
**Pourquoi :** une équipe métier oublie facilement une colonne.
**Prix à payer :** une colonne sensible mal nommée passe entre les mailles. Pour de vraies données, il faut aussi des masques de colonnes dans Unity Catalog.

## 23. Une table protégée ne donne que des totaux

**Choix :** quand la chaîne retire une colonne sensible d'une table, l'agent ne peut plus en sortir de ligne brute ni de résultat par personne. La règle est en code.
**Pourquoi :** au premier contrôle réel d'un agent Genie, le juge a signalé une liste de 20 lignes complètes. La table était sans danger, mais rien n'empêchait la même réponse sur les ventes de chaque client.
**Prix à payer :** une question légitime sur une vente précise est refusée. La règle lit le texte SQL : elle réduit le risque, elle ne remplace pas les droits et les masques d'Unity Catalog.
