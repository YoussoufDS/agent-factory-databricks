"""Transforme la plus ancienne proposition en attente en dossier d'agent, prêt pour une pull request.

Lancé par GitHub Actions avec le compte de service. Usage :
  python scripts/importer_proposition.py importer <description.md>
  python scripts/importer_proposition.py marquer <id> <statut>
"""

import json
import os
import sys
from pathlib import Path

import yaml

from agent_factory.entrepot_sql import client_et_entrepot, executer
from agent_factory.propositions import Proposition, colonnes_sensibles, generer, tables

AGENTS = Path(__file__).resolve().parent.parent / "src" / "agents_metier"
TABLE = "`agent_factory_prod`.`propositions`.`demandes`"


def version_suivante(dossier: Path) -> str:
    """Une nouvelle proposition du même agent Genie augmente sa version. Un agent en code n'est jamais écrasé."""
    if not dossier.exists():
        return "1.0.0"
    actuelle = yaml.safe_load((dossier / "fiche.yml").read_text(encoding="utf-8"))
    if not actuelle.get("genie"):
        sys.exit(f"{dossier.name} existe déjà et n'est pas un agent Genie.")
    majeure, mineure, _ = actuelle["version"].split(".")
    return f"{majeure}.{int(mineure) + 1}.0"


def decrire(p: Proposition, version: str, lues: list[str], sensibles: dict[str, list[str]]) -> str:
    """Texte de la pull request. Ce qui vient du formulaire reste dans un bloc de code : ni lien, ni mention."""
    contenu = json.dumps(p.model_dump(), ensure_ascii=False, indent=2).replace("```", "'''")
    retirees = [f"`{t}.{c}`" for t, noms in sensibles.items() for c in noms]
    return "\n".join(
        [
            f"Agent Genie `{p.nom}`, version {version}, proposé dans le portail.",
            "",
            f"- Tables lues : {', '.join(f'`{t}`' for t in lues)}",
            f"- Colonnes sensibles retirées par la chaîne : {', '.join(retirees) or 'aucune trouvée'}",
            "- Aucun code : seulement une configuration.",
            "- Auteur : dans la table `propositions.demandes`. Ce dépôt est public, son courriel n'y est pas copié.",
            "",
            "**À vérifier avant de fusionner :** l'équipe a-t-elle le droit d'utiliser ces tables, et la "
            "classification est-elle juste ?",
            "",
            "```json",
            contenu,
            "```",
            "",
        ]
    )


def importer(description: Path) -> None:
    lignes = executer(f"SELECT id, contenu FROM {TABLE} WHERE statut = 'a_examiner' ORDER BY date LIMIT 1")
    if not lignes:
        sys.exit("Aucune proposition en attente.")
    numero, contenu = lignes[0]
    p = Proposition(**json.loads(contenu))
    client, _ = client_et_entrepot()
    espace = client.genie.get_space(p.genie, include_serialized_space=True)
    if not espace.serialized_space:
        sys.exit("Configuration Genie illisible : partage l'agent avec le compte de service, niveau « Can edit ».")
    configuration = json.loads(espace.serialized_space)
    lues = tables(configuration)
    if not lues:
        sys.exit("Cet agent Genie n'utilise aucune table.")
    colonnes = {t: [c.name for c in client.tables.get(t).columns or []] for t in lues}
    sensibles = colonnes_sensibles(colonnes)

    dossier = AGENTS / p.nom
    version = version_suivante(dossier)
    dossier.mkdir(exist_ok=True)
    for nom, texte in generer(p, configuration, sensibles, version).items():
        (dossier / nom).write_text(texte, encoding="utf-8")
    description.write_text(decrire(p, version, lues, sensibles), encoding="utf-8")
    print(f"Dossier créé : {p.nom} {version}")
    if sortie := os.getenv("GITHUB_OUTPUT"):
        with open(sortie, "a", encoding="utf-8") as f:
            f.write(f"nom={p.nom}\nversion={version}\nid={numero}\n")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["importer", chemin]:
            importer(Path(chemin))
        case ["marquer", numero, "pr_ouverte" | "refusee" as statut]:
            executer(f"UPDATE {TABLE} SET statut = :statut WHERE id = :id", {"statut": statut, "id": numero})
        case _:
            sys.exit(__doc__)
