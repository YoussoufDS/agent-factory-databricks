"""Commandes : `agent-factory controler` et `agent-factory promouvoir`."""

import argparse
import sys
from pathlib import Path

from agent_factory.chaine import controler, mesures
from agent_factory.fiche import Fiche, calculer_risque, lire_yaml
from agent_factory.modeles import MODELES
from agent_factory.rapport import en_markdown
from agent_factory.registre import RegistreDelta, RegistreLocal, ligne_audit, promouvoir
from agent_factory.suivi import activer


def _registre(catalogue: str, schema: str):
    return RegistreDelta(catalogue, schema) if catalogue else RegistreLocal()


def _controler(args) -> int:
    suivi = None if args.hors_ligne else activer(args.experience)
    etat = controler(args.agent, args.fiche, args.hors_ligne, args.reformuler)
    m = mesures(etat)
    texte = en_markdown(etat, args.commit, args.hors_ligne)
    if suivi:
        suivi.log_params({"commit": args.commit, "fiche": args.fiche, **{f"modele_{k}": v for k, v in MODELES.items()}})
        suivi.log_metrics(m)
        suivi.set_tag("verdict", etat["verdict"])
        suivi.log_text(texte, "rapport.md")
        suivi.end_run()
    _registre(args.catalogue, args.schema).ajouter(
        "audits", ligne_audit(etat, args.commit, args.hors_ligne, args.agent, m, texte)
    )
    if not args.catalogue:
        Path("sorties", f"rapport_{Path(args.fiche).stem}.md").write_text(texte, encoding="utf-8")
    print(texte)
    return 2 if etat["verdict"] == "BLOQUE" else 0


def _promouvoir(args) -> int:
    fiche = Fiche(**lire_yaml(args.agent, args.fiche))
    source = _registre(args.catalogue_audit, args.schema)
    cible = _registre(args.catalogue, args.schema)
    promouvoir(source, cible, fiche, calculer_risque(fiche), args.commit, args.par, args.statut)
    print(f"{fiche.agent} {fiche.version} est inscrit au registre : {args.statut}.")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(prog="agent-factory")
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--agent", default="service_client")
    commun.add_argument("--fiche", default="fiche.yml")
    commun.add_argument("--commit", default="local")
    commun.add_argument("--catalogue", default="", help="Vide : fichiers locaux. Sinon : tables Delta.")
    commun.add_argument("--schema", default="gouvernance")
    sous = p.add_subparsers(required=True)

    c = sous.add_parser("controler", parents=[commun], help="Vérifie, évalue, attaque et juge un agent")
    c.add_argument("--hors-ligne", action="store_true", help="Modèles simulés, sans Databricks")
    c.add_argument("--reformuler", action="store_true", help="L'agent attaquant reformule chaque attaque")
    c.add_argument("--experience", default="", help="Chemin de l'expérience MLflow")
    c.set_defaults(action=_controler)

    m = sous.add_parser("promouvoir", parents=[commun], help="Inscrit un agent audité en production")
    m.add_argument("--catalogue-audit", default="", help="Catalogue où se trouve la preuve d'audit")
    m.add_argument("--par", default="inconnu")
    m.add_argument("--statut", choices=["approuve", "en_service"], default="approuve")
    m.set_defaults(action=_promouvoir)

    args = p.parse_args()
    code = args.action(args)
    if code:
        # Pas de sys.exit(0) : un job Databricks peut le lire comme un échec.
        sys.exit(code)


if __name__ == "__main__":
    main()
