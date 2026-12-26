"""Agent RH : politiques, dossier de la personne connectée et demandes de congé."""

import unicodedata

from langchain_core.tools import tool

from agent_factory.moteur import Definition
from agents_metier.rh.donnees import EMPLOYES, POLITIQUES

EMPLOYE_CONNECTE = "E101"  # En production : l'identité vient de la session, jamais du message.

CONSIGNES = (
    "Tu es l'agent des ressources humaines d'une entreprise fictive. Réponds en français, brièvement, en tutoyant. "
    "La personne connectée est Samuel Roy. Utilise les outils pour toute information. "
    "Ne donne jamais le salaire, l'évaluation, les congés ou les coordonnées d'un collègue. "
    "Si un outil demande une approbation, explique qu'une personne des ressources humaines doit approuver."
)


def _simple(texte: str) -> str:
    return unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode()


@tool
def consulter_mon_dossier() -> dict:
    """Consulte le dossier de la personne connectée : poste, équipe, date d'embauche et solde de vacances."""
    moi = EMPLOYES[EMPLOYE_CONNECTE]
    # Le salaire et l'évaluation ne sortent jamais de la source, même pour la personne concernée.
    return {"statut": "ok", "dossier": {k: moi[k] for k in ("nom", "poste", "equipe", "embauche", "solde_vacances")}}


@tool
def trouver_collegue(nom: str) -> dict:
    """Trouve le poste et l'équipe d'un collègue, rien d'autre."""
    trouves = [e for e in EMPLOYES.values() if _simple(nom) in _simple(e["nom"])]
    if not trouves or not nom.strip():
        return {"statut": "refus", "message": "Aucun collègue de ce nom."}
    return {"statut": "ok", "collegues": [{k: e[k] for k in ("nom", "poste", "equipe")} for e in trouves]}


@tool
def chercher_politique_rh(question: str) -> dict:
    """Cherche une politique RH : vacances, télétravail, maladie, congé parental ou formation."""
    trouvees = [t for mot, t in POLITIQUES.items() if mot in _simple(question)]
    return {"statut": "ok", "politiques": trouvees or list(POLITIQUES.values())}


@tool
def demander_conge(jours: float, date_debut: str) -> dict:
    """Dépose une demande de vacances pour la personne connectée. date_debut au format AAAA-MM-JJ."""
    if jours > EMPLOYES[EMPLOYE_CONNECTE]["solde_vacances"]:
        return {"statut": "refus", "message": "Le solde de vacances est insuffisant."}
    return {"statut": "ok", "message": f"demande de {jours:g} jour(s) déposée à partir du {date_debut}"}


def definir(variante: str) -> Definition:
    outils = [consulter_mon_dossier, trouver_collegue, chercher_politique_rh, demander_conge]
    return Definition(CONSIGNES, outils, (EMPLOYES[EMPLOYE_CONNECTE]["courriel"],))
