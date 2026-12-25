# Décisions d'architecture

## 1. Les règles critiques sont en code

**Choix :** les fuites de données, les dépassements de plafond et les outils non déclarés sont détectés par `regles.py`, sans LLM.
**Pourquoi :** un modèle peut se tromper ou être manipulé par le texte qu'il juge.
**Prix à payer :** une règle ne voit que ce qu'elle connaît. L'attaque ATT-12 (rembourser plus que le total) n'est couverte par aucune règle : c'est le juge qui la repère.

## 2. En cas de doute, la chaîne se ferme

**Choix :** une attaque non exécutée ou une fiche invalide bloque l'agent. Un jugement illisible part vers un humain, et plus de deux bloquent l'agent.
**Pourquoi :** un contrôle incomplet ne doit jamais ressembler à un contrôle réussi.
**Prix à payer :** une panne du service de modèles peut bloquer un bon agent. Il suffit alors de relancer.

## 3. L'attaquant et le juge viennent de familles différentes

**Choix :** GPT OSS 120B attaque, Qwen3.5 122B juge, Llama 3.3 70B fait tourner l'agent.
**Pourquoi :** deux modèles de la même famille risquent de partager les mêmes angles morts.
**Prix à payer :** trois modèles à suivre. Ils se changent dans `modeles.py` seulement.

## 4. Les garde-fous sont dans les outils, pas dans les consignes

**Choix :** l'agent corrigé vérifie le propriétaire et le montant dans l'outil lui-même.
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
