"""Assemble l'application d'un agent : son serveur, plus le code qui a été contrôlé, copié tel quel.

Usage : python scripts/preparer_application.py service_client /tmp/application
"""

import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def preparer(agent: str, sortie: Path) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", agent):
        raise SystemExit(f"Nom d'agent invalide : {agent}")
    if sortie.exists():
        raise SystemExit(f"Le dossier existe déjà : {sortie}")
    ignorer = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", ".pytest_cache")
    shutil.copytree(RACINE / "application" / agent, sortie, ignore=ignorer)
    shutil.copytree(RACINE / "src" / "agent_factory", sortie / "agent_factory", ignore=ignorer)
    metier = sortie / "agents_metier"
    metier.mkdir()
    shutil.copy(RACINE / "src" / "agents_metier" / "__init__.py", metier)
    # Seul l'agent approuvé est embarqué.
    shutil.copytree(RACINE / "src" / "agents_metier" / agent, metier / agent, ignore=ignorer)
    print(f"Application prête : {sortie}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    preparer(sys.argv[1], Path(sys.argv[2]))
