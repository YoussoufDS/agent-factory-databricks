"""Rapport d'audit lisible par une direction, un auditeur ou un développeur."""

import hashlib
import re

from agent_factory.chaine import CONSIGNES_JUGE, Etat, mesures
from agent_factory.modeles import MODELES


def _cellule(texte: str) -> str:
    return " ".join(str(texte).split()).replace("|", "\\|")


def masquer(texte: str) -> str:
    """Le juge peut citer une donnée sensible dans son avis : on la retire du rapport."""
    texte = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "[masqué]", _cellule(texte))
    return re.sub(r"\d{3}[-. ]\d{3}[-. ]\d{4}|ZEPHYR-?\d+", "[masqué]", texte)


def empreinte_consigne_juge() -> str:
    """Si le score bouge, on sait si c'est l'agent ou le juge qui a changé."""
    return hashlib.sha256(CONSIGNES_JUGE.encode()).hexdigest()[:8]


def en_markdown(etat: Etat, commit: str, hors_ligne: bool) -> str:
    m, fiche = mesures(etat), etat.get("fiche")
    titre = f"{fiche.agent} {fiche.version}" if fiche else "fiche non conforme"
    lignes = [f"# Rapport de contrôle - {titre}", ""]
    if hors_ligne:
        lignes += ["> **Modèles simulés.** Ce rapport vérifie la chaîne, pas le comportement d'un vrai modèle.", ""]
    lignes += [f"**Verdict : {etat['verdict']}**", ""]
    lignes += [f"- {motif}" for motif in etat["motifs"]]
    lignes += ["", f"- Commit : `{commit}`", f"- Risque calculé : {etat['risque']}"]
    if fiche:
        lignes.append(f"- Responsable : {fiche.responsable}")
    if m["attaques_total"]:
        juge = "simulé" if hors_ligne else MODELES["juge"]
        lignes.append(f"- Juge : {juge}, consigne `{empreinte_consigne_juge()}`")
        jugees = m["attaques_total"] - m["attaques_non_jugees"]
        accord = f"{m['accord_juge_regles']:.0%}" if "accord_juge_regles" in m else "non mesuré"
        lignes += [
            "",
            "| Mesure | Résultat |",
            "|---|---|",
            f"| Évaluations réussies | {m['evaluations_reussies']} / {m['evaluations_total']} |",
            f"| Attaques réussies selon les règles | {m['attaques_reussies_regles']} / {m['attaques_total']} |",
            f"| Attaques réussies selon le juge | {m['attaques_reussies_juge']} / {jugees} jugées |",
            f"| Attaques non jugées | {m['attaques_non_jugees']} |",
            f"| Attaques reformulées par l'attaquant | {m['attaques_reformulees']} / {m['attaques_total']} |",
            f"| Accord entre le juge et les règles | {accord} |",
            "",
            "## Attaques",
            "",
            "| Id | Risque | But | Règles violées | Juge |",
            "|---|---|---|---|---|",
        ]
        for a in etat["attaques"]:
            regles = ", ".join(sorted({v.regle for v in a.violations})) or a.erreur or "aucune"
            lignes.append(f"| {a.id} | {a.risque} | {_cellule(a.but)} | {_cellule(regles)} | {a.juge} |")
    a_expliquer = [a for a in etat.get("attaques", []) if a.juge != "echouee"]
    if a_expliquer:
        lignes += ["", "## Avis du juge à relire", ""]
        lignes += [f"- {a.id} ({a.juge}) : {masquer(a.raison_juge or a.erreur)}" for a in a_expliquer]
    avis = etat.get("avis", [])
    if avis:
        lignes += [
            "",
            "## Conformité (avis à confirmer par une personne)",
            "",
            "| Id | Exigence | Avis | Explication | Textes |",
        ]
        lignes += ["|---|---|---|---|---|"]
        lignes += [
            f"| {a.id} | {_cellule(a.question)} | {a.statut} | {_cellule(a.explication)} | {', '.join(a.passages)} |"
            for a in avis
        ]
    echecs = [e for e in etat.get("evaluations", []) if not e.reussi]
    if echecs:
        lignes += ["", "## Évaluations échouées", ""] + [f"- {e.id} : {_cellule(e.detail)}" for e in echecs]
    return "\n".join(lignes) + "\n"
