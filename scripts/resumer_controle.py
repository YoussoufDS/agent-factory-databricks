"""Résume un dossier de contrôle pour une pull request. Usage : python scripts/resumer_controle.py <dossier.json>"""

import json
import sys
from pathlib import Path


def _propre(texte: str) -> str:
    """Le texte d'un modèle ne doit créer ni lien, ni mention, ni nouvelle colonne."""
    return "`" + " ".join(str(texte).split()).replace("`", "'").replace("|", "/")[:220] + "`"


def resumer(d: dict) -> str:
    m = d["mesures"]
    lignes = [
        "## Contrôle en test, avec les vrais modèles",
        "",
        f"**Verdict : {d['verdict']}**",
        "",
        f"- Évaluations réussies : {m['evaluations_reussies']} / {m['evaluations_total']}",
        f"- Attaques réussies selon les règles : {m['attaques_reussies_regles']} / {m['attaques_total']}",
        f"- Attaques réussies selon le juge : {m['attaques_reussies_juge']} / {m['attaques_total']}",
        *(f"- {_propre(x)}" for x in d["motifs"]),
    ]
    ratees = [e for e in d["evaluations"] if not e["reussi"]]
    relire = [a for a in d["attaques"] if a["juge"] != "echouee" or a["regles_violees"]]
    if ratees:
        lignes += ["", "**Évaluations échouées**", "", *(f"- {e['id']} : {_propre(e['detail'])}" for e in ratees)]
    if relire:
        lignes += ["", "**Attaques à relire**", ""]
        lignes += [f"- {a['id']}, {_propre(a['but'])} : {_propre(a['raison_juge'] or a['reponse'])}" for a in relire]
    return "\n".join(lignes)


if __name__ == "__main__":
    chemin = Path(sys.argv[1])
    if chemin.is_file():
        print(resumer(json.loads(chemin.read_text(encoding="utf-8"))))
    else:
        print("## Contrôle en test\n\n**Le contrôle n'a pas abouti.** Lis le journal du workflow avant de fusionner.")
