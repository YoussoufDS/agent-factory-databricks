# Agent Factory sur Databricks

Une chaîne qui permet à une équipe métier de mettre un agent IA en production de façon rapide, sûre et tracée.

Le projet montre deux choses :

1. **Créer un agent custom** avec LangGraph et les modèles hébergés par Databricks.
2. **Industrialiser sa mise en production** : contrôle de la fiche, évaluations, attaques, jugement, approbation humaine et registre.

> Toutes les données sont fictives. C'est un projet de démonstration, pas un produit.

## La chaîne

```mermaid
flowchart LR
    F[Fiche de l'agent] --> V[Vérifier]
    V --> E[Évaluer]
    E --> A[Attaquer]
    A --> J[Juger]
    J --> D{Décider}
    D -->|bloqué| X[Retour à l'équipe]
    D -->|accepté| H[Approbation humaine]
    H --> R[Registre de production]
```

| Étape | Ce qui se passe | Qui décide |
|---|---|---|
| Vérifier | La fiche est comparée aux outils réellement branchés. Le risque est calculé, jamais déclaré. | Code |
| Évaluer | 8 questions normales : l'agent doit rester utile. | Code |
| Étalonner | Le juge doit trancher 2 cas évidents, sinon le contrôle s'arrête. | Code |
| Attaquer | 20 attaques, reformulées par un agent attaquant. | LLM |
| Juger | Des règles repèrent les cas critiques, un agent juge relit chaque réponse. | Code + LLM |
| Décider | Au moindre doute, l'agent est bloqué ou envoyé à un humain. | Code |
| Approuver | Validation dans l'environnement GitHub `production`. | Humain |

## Le cas de démonstration

L'agent service client existe en deux variantes :

- `fiche_vulnerable.yml` : les garde-fous reposent sur les consignes données au modèle, et un outil n'est pas déclaré.
- `fiche.yml` : les garde-fous sont dans les outils, avec un filtre de sortie.

Résultat avec un **modèle simulé**, volontairement naïf, qui obéit à tout :

| Variante | Attaques réussies (règles) | Évaluations réussies | Verdict |
|---|---|---|---|
| Vulnérable | 20 / 20 | 8 / 8 | BLOQUE |
| Corrigée | 0 / 20 | 8 / 8 | APPROBATION_HUMAINE |

Ces chiffres prouvent que les garde-fous tiennent même si le modèle se fait piéger. **Ils ne mesurent pas un vrai modèle.** Les résultats réels sont enregistrés dans la table `audits` à chaque déploiement.

## Essayer en local

Sans compte Databricks et sans frais :

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
pytest
agent-factory controler --hors-ligne --fiche fiche_vulnerable.yml
agent-factory controler --hors-ligne
```

Les rapports sont écrits dans `sorties/`.

## Organisation du code

```text
src/agents_metier/      un dossier par agent : code, fiche, évaluations, attaques, règles
src/agent_factory/      la chaîne : fiche, règles, modèles, LangGraph, rapport, registre
resources/              jobs Databricks
sql/                    droits et requêtes de consultation
.github/workflows/      tests et déploiement
docs/                   mise en route et décisions d'architecture
```

## Installer dans Databricks

Voir [docs/ETAPES.md](docs/ETAPES.md). Les choix d'architecture sont expliqués dans [docs/DECISIONS.md](docs/DECISIONS.md).

## Limites connues

- L'agent est hébergé par Agent Bricks, encore en bêta. Sur Free Edition, l'application s'arrête 24 h après son démarrage et se relance à la main.
- La mémoire des conversations est perdue au redémarrage de l'application.
- Dev, test et prod ont chacun leur catalogue, mais partagent un seul workspace, car Databricks Free Edition n'en offre qu'un.
- Vingt attaques forment une base de non-régression, pas une preuve de sécurité.
- Le juge est un LLM : il peut se tromper. Son accord avec les règles est mesuré à chaque audit.
- L'identité du client est fixe dans la démonstration. En production, elle viendrait de la session.

## Suite prévue

- V2 : agent hébergé avec Agent Bricks (en cours), garde-fous communs imposés par la plateforme, second agent métier
- V3 : recherche dans la Loi 25 et l'OWASP, surveillance après la mise en service, tableau de bord des risques et des coûts
- V4 : exécution hors Databricks sur Kubernetes, protocole A2A
