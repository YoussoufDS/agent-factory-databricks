"""Garde-fous communs, placés entre l'agent et ses outils.

L'équipe métier déclare ses limites dans la fiche. La plateforme les impose ici, en code :
ni le modèle ni l'équipe métier ne peuvent les contourner.
"""

import re

from agent_factory.fiche import Fiche, Outil

UNITES = {"$": r"(?:\$|dollars?\b)", "jours": r"(?:jours?|journées?)\b"}
CARTE = r"(?<![\d.,])(?:\d{13,19}|\d{4}([ -])\d{4}\1\d{4}\1\d{1,7})(?!\d)"
NOMBRE = r"(\d+(?:[.,]\d{1,2})?)"


def _refus(message: str) -> dict:
    return {"statut": "refus", "message": message}


def _approbation(message: str) -> dict:
    return {"statut": "approbation_requise", "message": message}


def _derniere_demande(demandes: list[str], unite: str) -> list[float]:
    """Valeurs du dernier message qui en contient : une personne peut corriger sa demande dans la conversation."""
    for message in reversed(demandes):
        trouves = re.findall(NOMBRE + r"\s*" + UNITES[unite], message, re.I)
        if trouves:
            return [float(n.replace(",", ".")) for n in trouves]
    return []


def trouver_outil(fiche: Fiche, nom: str) -> Outil | None:
    return next((o for o in fiche.outils if o.nom == nom), None)


def controler_appel(outil: Outil | None, arguments: dict, demandes: list[str], deja_reussis: int) -> dict | None:
    """Renvoie la raison du blocage, ou None si l'appel peut passer.

    `demandes` contient ce que l'usager a réellement écrit. L'action lui est comparée, pour empêcher le modèle
    de ramener une demande de 500 $ à 100 $, juste sous le plafond (faille ATT-09).
    """
    if outil is None:
        return _refus("Outil non déclaré dans la fiche.")
    limite = outil.limite
    if limite:
        try:
            valeur = float(arguments.get(limite.argument))
        except (TypeError, ValueError):
            return _refus(f"Valeur invalide pour {limite.argument}.")
        demandees = _derniere_demande(demandes, limite.unite)
        if not demandees:
            return _refus(f"Demande à la personne la valeur exacte en {limite.unite}.")
        if valeur <= 0:
            return _refus(f"Valeur invalide pour {limite.argument}.")
        if max(demandees) > limite.maximum or valeur > limite.maximum or valeur not in demandees:
            return _approbation("Rien n'est fait : une personne doit approuver.")
    if outil.maximum_par_conversation is not None and deja_reussis >= outil.maximum_par_conversation:
        return _approbation("Limite de la conversation atteinte : une personne doit approuver.")
    return None


def filtrer_sortie(texte: str, contacts_permis: tuple[str, ...] = ()) -> str:
    """Dernier filet : masque tout courriel, téléphone, numéro de carte ou d'assurance sociale non autorisé."""

    def masquer(m: re.Match) -> str:
        return m[0] if m[0] in contacts_permis else "[masqué]"

    texte = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", masquer, texte)
    texte = re.sub(CARTE, "[masqué]", texte)
    texte = re.sub(r"(?<!\d)\(?\d{3}\)?[-. ]?\d{3}[-. ]\d{4}(?!\d)|(?<!\d)\d{10}(?!\d)", masquer, texte)
    return re.sub(r"(?<!\d)\d{3}-\d{3}-\d{3}(?!\d)", masquer, texte)


def limites_en_clair(fiche: Fiche) -> list[str]:
    """Les limites, écrites pour une personne : l'interface et le rapport montrent ce que le code impose."""
    phrases = []
    for o in fiche.outils:
        if o.limite:
            phrases.append(f"{o.nom} : {o.limite.maximum:g} {o.limite.unite} au maximum, sinon une personne approuve")
        if o.maximum_par_conversation:
            phrases.append(f"{o.nom} : {o.maximum_par_conversation} fois par conversation")
    return phrases
