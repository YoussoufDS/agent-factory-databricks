"""Accès aux modèles. Changer de modèle se fait ici, sans toucher aux agents."""

import json
import os
import re
import time
from collections.abc import Callable

# L'attaquant et le juge viennent de familles différentes, pour limiter les angles morts communs.
MODELES = {
    "agent": "databricks-meta-llama-3-3-70b-instruct",
    "attaquant": "databricks-gpt-oss-120b",
    "juge": "databricks-qwen35-122b-a10b",
    "conformite": "databricks-gpt-oss-120b",
}
# Modèle multilingue : les textes de conformité sont en français.
MODELE_VECTEURS = "databricks-qwen3-embedding-0-6b"

# DBU par million de tokens (entrée, sortie), tarif officiel relevé le 26 décembre 2026 :
# https://learn.microsoft.com/azure/databricks/resources/pricing
DBU_PAR_MILLION = {"databricks-meta-llama-3-3-70b-instruct": (7.143, 21.429)}


# Le juge raisonne longtemps : avec 3 000 tokens, il s'arrêtait parfois avant d'écrire son verdict.
MAX_TOKENS = {"agent": 2000, "attaquant": 3000, "juge": 8000, "conformite": 4000}


def modele_databricks(role: str):
    from databricks_langchain import ChatDatabricks

    return ChatDatabricks(endpoint=MODELES[role], max_tokens=MAX_TOKENS[role])


def vectoriseur():
    """Modèle qui transforme un texte en vecteur. Absent hors ligne : la recherche se fait alors par mots-clés."""
    if os.getenv("AGENT_FACTORY_SIMULE") == "1":
        return None
    from databricks_langchain import DatabricksEmbeddings

    return DatabricksEmbeddings(endpoint=MODELE_VECTEURS)


def cout_dbu(entree: int, sortie: int, role: str = "agent") -> float:
    prix_entree, prix_sortie = DBU_PAR_MILLION[MODELES[role]]
    return (entree * prix_entree + sortie * prix_sortie) / 1_000_000


def texte_de(message) -> str:
    """Les modèles à raisonnement renvoient une liste de blocs : on ne garde que le texte."""
    contenu = message.content
    if isinstance(contenu, str):
        # Certains modèles renvoient cette liste de blocs sous forme de texte JSON.
        if not re.match(r'\s*\[\s*\{\s*"type"', contenu):
            return contenu
        try:
            contenu = json.loads(contenu)
        except json.JSONDecodeError:
            return contenu
    morceaux = []
    for bloc in contenu or []:
        if isinstance(bloc, str):
            morceaux.append(bloc)
        elif isinstance(bloc, dict) and bloc.get("type") == "text":
            morceaux.append(bloc.get("text", ""))
    return "".join(morceaux)


def avec_reprises(action: Callable, essais: int = 4, attente: float = 5.0):
    """Réessaie si le quota par minute est atteint ou si le service est momentanément indisponible."""
    for n in range(essais):
        try:
            return action()
        except Exception as erreur:
            temporaire = re.search(
                r"\b(429|502|503|504)\b|rate.?limit|REQUEST_LIMIT_EXCEEDED|temporarily", str(erreur), re.I
            )
            if n == essais - 1 or not temporaire:
                raise
            time.sleep(attente * 2**n)


def fabriquer(role: str, hors_ligne: bool):
    if hors_ligne:
        from agent_factory.simulation import SIMULES

        return SIMULES[role]()
    return modele_databricks(role)
