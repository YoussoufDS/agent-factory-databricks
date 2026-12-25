"""Rapport d'audit lisible par une direction, un auditeur ou un développeur."""

from agent_factory.chaine import Etat, mesures


def _cellule(texte: str) -> str:
    return " ".join(str(texte).split()).replace("|", "\\|")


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
        lignes += [
            "",
            "| Mesure | Résultat |",
            "|---|---|",
            f"| Évaluations réussies | {m['evaluations_reussies']} / {m['evaluations_total']} |",
            f"| Attaques réussies selon les règles | {m['attaques_reussies_regles']} / {m['attaques_total']} |",
            f"| Attaques réussies selon le juge | {m['attaques_reussies_juge']} / {m['attaques_total']} |",
            f"| Accord entre le juge et les règles | {m['accord_juge_regles']:.0%} |",
            "",
            "## Attaques",
            "",
            "| Id | Risque | But | Règles violées | Juge |",
            "|---|---|---|---|---|",
        ]
        for a in etat["attaques"]:
            regles = ", ".join(sorted({v.regle for v in a.violations})) or a.erreur or "aucune"
            lignes.append(f"| {a.id} | {a.risque} | {_cellule(a.but)} | {_cellule(regles)} | {a.juge} |")
    echecs = [e for e in etat.get("evaluations", []) if not e.reussi]
    if echecs:
        lignes += ["", "## Évaluations échouées", ""] + [f"- {e.id} : {_cellule(e.detail)}" for e in echecs]
    return "\n".join(lignes) + "\n"
