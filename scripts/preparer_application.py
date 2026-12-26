"""Assemble le portail : le serveur, le code contrôlé copié tel quel, et les dossiers de contrôle.

Usage : python scripts/preparer_application.py <dossiers> <sortie> [--commit SHA] [--accepter-simule]
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent
IGNORER = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", ".pytest_cache")


def verifier(dossiers: Path, commit: str, accepter_simule: bool) -> list[str]:
    """Refuse d'assembler un portail dont un agent n'a pas une preuve valable, de la même version et du même commit."""
    problemes = []
    for fiche in sorted((RACINE / "src" / "agents_metier").glob("*/fiche.yml")):
        nom, version = fiche.parent.name, yaml.safe_load(fiche.read_text(encoding="utf-8"))["version"]
        chemin = dossiers / f"{nom}.json"
        if not chemin.is_file():
            problemes.append(f"{nom} : aucun dossier de contrôle")
            continue
        d = json.loads(chemin.read_text(encoding="utf-8"))
        if d["version"] != version:
            problemes.append(f"{nom} : dossier de la version {d['version']}, pas {version}")
        if d["verdict"] == "BLOQUE":
            problemes.append(f"{nom} : agent bloqué")
        if d["simule"] and not accepter_simule:
            problemes.append(f"{nom} : contrôle simulé")
        if commit and d["commit"] != commit:
            problemes.append(f"{nom} : dossier d'un autre commit")
    return problemes


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dossiers", type=Path)
    p.add_argument("sortie", type=Path)
    p.add_argument("--commit", default="")
    p.add_argument("--accepter-simule", action="store_true", help="Pour les tests seulement")
    args = p.parse_args()

    if args.sortie.exists():
        sys.exit(f"Le dossier existe déjà : {args.sortie}")
    problemes = verifier(args.dossiers, args.commit, args.accepter_simule)
    if problemes:
        sys.exit("Portail non assemblé :\n- " + "\n- ".join(problemes))
    shutil.copytree(RACINE / "application" / "portail", args.sortie, ignore=IGNORER)
    for paquet in ("agent_factory", "agents_metier"):
        shutil.copytree(RACINE / "src" / paquet, args.sortie / paquet, ignore=IGNORER)
    shutil.copytree(args.dossiers, args.sortie / "dossiers")
    print(f"Portail prêt : {args.sortie}")


if __name__ == "__main__":
    main()
