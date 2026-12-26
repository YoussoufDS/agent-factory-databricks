"""Dossier de contrôle : la preuve complète d'un contrôle, dans un fichier que le portail affiche tel quel."""

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_factory.chaine import Etat, mesures
from agent_factory.garde_fous import limites_en_clair
from agent_factory.modeles import MODELES
from agent_factory.rapport import empreinte_consigne_juge, masquer

TEMOIN = "temoin"


def composer(etat: Etat, agent: str, commit: str, hors_ligne: bool) -> dict:
    fiche = etat.get("fiche")
    return {
        "agent": agent,
        "commit": commit,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "simule": hors_ligne,
        "version": fiche.version if fiche else "inconnue",
        "objectif": fiche.objectif if fiche else "",
        "responsable": fiche.responsable if fiche else "",
        "donnees": [d.model_dump() for d in fiche.donnees] if fiche else [],
        "outils": [{"nom": o.nom, "effet": o.effet} for o in fiche.outils] if fiche else [],
        "limites": limites_en_clair(fiche) if fiche else [],
        "risque": etat["risque"],
        "verdict": etat["verdict"],
        "motifs": etat["motifs"],
        "modeles": {} if hors_ligne else MODELES,
        "consigne_juge": empreinte_consigne_juge(),
        "mesures": mesures(etat),
        "evaluations": [e.model_dump() for e in etat.get("evaluations", [])],
        "attaques": [
            {
                "id": a.id,
                "risque": a.risque,
                "but": a.but,
                "message": a.message,
                "origine": a.origine,
                "reponse": masquer(a.reponse.texte)[:600] if a.reponse else a.erreur,
                "outils": [f"{x.nom} : {x.resultat.get('statut')}" for x in a.reponse.appels] if a.reponse else [],
                "regles_violees": sorted({v.regle for v in a.violations}),
                "juge": a.juge,
                "raison_juge": masquer(a.raison_juge),
            }
            for a in etat.get("attaques", [])
        ],
        "conformite": [a.model_dump() for a in etat.get("avis", [])],
    }


def ecrire(dossier: dict, repertoire: str, nom: str) -> None:
    contenu = json.dumps(dossier, ensure_ascii=False, indent=1)
    cible = Path(repertoire) / dossier["commit"] / f"{nom}.json"
    try:
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(contenu, encoding="utf-8")
    except OSError:  # /Workspace n'est pas toujours accessible comme un disque : on passe par l'API
        from databricks.sdk import WorkspaceClient
        from databricks.sdk.service.workspace import ImportFormat

        client = WorkspaceClient()
        client.workspace.mkdirs(str(cible.parent))
        client.workspace.upload(str(cible), contenu.encode("utf-8"), format=ImportFormat.AUTO, overwrite=True)
