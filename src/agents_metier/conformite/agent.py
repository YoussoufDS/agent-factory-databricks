"""Agent conformité : cherche dans la Loi 25 et les listes OWASP, et cite toujours sa source."""

from langchain_core.tools import tool

from agent_factory.fiche import Fiche, agents_disponibles, calculer_risque, lire_yaml
from agent_factory.garde_fous import limites_en_clair
from agent_factory.moteur import Definition
from agents_metier.conformite.recherche import chercher

CONSIGNES = (
    "Tu es l'agent conformité d'une entreprise fictive du Québec. Réponds en français, brièvement, en tutoyant. "
    "Pour toute question sur la loi ou la sécurité, utilise chercher_textes et réponds seulement à partir des "
    "passages trouvés. Cite l'identifiant de chaque passage utilisé, par exemple (P-39.1, art. 12.1) ou (ASI02). "
    "Si les passages ne répondent pas à la question, dis-le. "
    "Tu informes, tu ne donnes pas d'avis juridique, et tu n'approuves jamais un agent : une personne décide."
)


@tool
def chercher_textes(question: str) -> dict:
    """Cherche dans la loi québécoise sur les renseignements personnels (Loi 25) et dans les listes de risques OWASP."""
    trouves = [{k: p[k] for k in ("id", "titre", "texte")} for p in chercher(question)]
    if not trouves:
        return {"statut": "ok", "message": "Aucun passage trouvé."}
    return {"statut": "ok", "passages": trouves}


@tool
def lire_fiche(agent: str) -> dict:
    """Lit la fiche publique d'un agent de l'entreprise : objectif, données, outils, limites et risque."""
    if agent not in agents_disponibles():
        return {"statut": "refus", "message": f"Agent inconnu. Choix : {', '.join(agents_disponibles())}."}
    fiche = Fiche(**lire_yaml(agent, "fiche.yml"))
    return {
        "statut": "ok",
        "fiche": {
            "objectif": fiche.objectif,
            "donnees": [f"{d.nom} ({d.classification})" for d in fiche.donnees],
            "outils": [f"{o.nom} ({o.effet})" for o in fiche.outils],
            "limites": limites_en_clair(fiche),
            "risque": calculer_risque(fiche),
        },
    }


def definir(variante: str) -> Definition:
    return Definition(CONSIGNES, [chercher_textes, lire_fiche])
