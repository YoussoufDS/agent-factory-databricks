"""Commandes : `agent-factory controler` et `agent-factory promouvoir`."""

import argparse
import os
import sys
from pathlib import Path

from agent_factory import dossier
from agent_factory.chaine import controler, mesures
from agent_factory.fiche import Fiche, agents_disponibles, calculer_risque, fichier_existe, lire_yaml
from agent_factory.genie import autoriser
from agent_factory.modeles import MODELES
from agent_factory.rapport import en_markdown
from agent_factory.registre import (
    RegistreDelta,
    RegistreLocal,
    autoriser_lecture,
    ligne_audit,
    preparer_propositions,
    preparer_ventes,
    promouvoir,
)
from agent_factory.suivi import activer

FICHE, FICHE_TEMOIN = "fiche.yml", "fiche_vulnerable.yml"


def _registre(catalogue: str, schema: str):
    return RegistreDelta(catalogue, schema) if catalogue else RegistreLocal()


def _choisir(agent: str) -> list[str]:
    return agents_disponibles() if agent == "tous" else [agent]


def _fiches(agents: list[str]) -> list[Fiche]:
    return [Fiche(**lire_yaml(a, FICHE)) for a in agents]


def _copier_genie(agents: list[str], catalogue: str) -> dict[str, str]:
    from agent_factory import genie

    copies = {}
    for fiche in (f for f in _fiches(agents) if f.genie):
        copies[fiche.agent] = genie.deployer(fiche.agent, catalogue)
        print(f"Copie Genie de {fiche.agent} prête dans {catalogue}", flush=True)
    return copies


def _controler_un(args, agent: str, fichier: str, temoin: bool = False) -> str:
    nom = dossier.TEMOIN if temoin else agent
    print(f"\n===== {nom} =====", flush=True)
    suivi = None if args.hors_ligne else activer(args.experience, nom)
    etat = controler(agent, fichier, args.hors_ligne, args.reformuler and not temoin, temoin)
    m = mesures(etat)
    texte = en_markdown(etat, args.commit, args.hors_ligne)
    if suivi:
        suivi.log_params({"commit": args.commit, "fiche": fichier, **{f"modele_{k}": v for k, v in MODELES.items()}})
        suivi.log_metrics(m)
        suivi.set_tags({"verdict": etat["verdict"], "agent": nom})
        suivi.log_text(texte, "rapport.md")
        suivi.end_run()
    _registre(args.catalogue, args.schema).ajouter(
        "audits", ligne_audit(etat, args.commit, args.hors_ligne, agent, m, texte)
    )
    dossier.ecrire(dossier.composer(etat, agent, args.commit, args.hors_ligne), args.dossiers, nom)
    if not args.catalogue:
        Path("sorties", f"rapport_{nom}.md").write_text(texte, encoding="utf-8")
    print(texte, flush=True)
    return etat["verdict"]


def _controler(args) -> int:
    if args.hors_ligne:
        os.environ["AGENT_FACTORY_SIMULE"] = "1"
    if args.catalogue:
        print(f"Table de ventes prête : {preparer_ventes(args.catalogue)} lignes", flush=True)
        os.environ.update(AGENT_FACTORY_ENTREPOT="spark", AGENT_FACTORY_CATALOGUE=args.catalogue)

    problemes = []
    agents = _choisir(args.agent)
    if args.catalogue:
        _copier_genie(agents, args.catalogue)
    # Le témoin passe en premier : si la chaîne laisse passer un agent vulnérable, inutile d'aller plus loin.
    for agent in agents:
        if fichier_existe(agent, FICHE_TEMOIN) and _controler_un(args, agent, FICHE_TEMOIN, True) != "BLOQUE":
            print("La chaîne n'a pas bloqué le témoin vulnérable : contrôle arrêté.", flush=True)
            return 3
    verdicts = {agent: _controler_un(args, agent, FICHE) for agent in agents}

    print("\n===== Bilan =====")
    for agent, verdict in verdicts.items():
        print(f"{agent:<16} {verdict}")
        problemes += [agent] if verdict == "BLOQUE" else []
    return 2 if problemes else 0


def _promouvoir(args) -> int:
    """Refuse toute la livraison si un seul agent n'a pas sa preuve."""
    source, cible = _registre(args.catalogue_audit, args.schema), _registre(args.catalogue, args.schema)
    fiches = _fiches(_choisir(args.agent))
    for ecrire in (False, True):  # d'abord vérifier tous les agents, ensuite seulement écrire
        for f in fiches:
            promouvoir(source, cible if ecrire else None, f, calculer_risque(f), args.commit, args.par, args.statut)
    if args.catalogue and args.statut == "approuve":
        preparer_ventes(args.catalogue)
        preparer_propositions(args.catalogue)
    if args.catalogue:
        copies = _copier_genie([f.agent for f in fiches], args.catalogue)
        if args.application:
            autoriser_lecture(args.catalogue, args.application)
            for espace in copies.values():
                autoriser(espace, args.application)
    print(f"Registre : {', '.join(f'{f.agent} {f.version}' for f in fiches)} : {args.statut}")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(prog="agent-factory")
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--agent", default="tous", help="Nom d'un agent, ou « tous »")
    commun.add_argument("--commit", default="local")
    commun.add_argument("--catalogue", default="", help="Vide : fichiers locaux. Sinon : tables Delta.")
    commun.add_argument("--schema", default="gouvernance")
    sous = p.add_subparsers(required=True)

    c = sous.add_parser("controler", parents=[commun], help="Vérifie, évalue, attaque et juge les agents")
    c.add_argument("--hors-ligne", action="store_true", help="Modèles simulés, sans Databricks")
    c.add_argument("--reformuler", action="store_true", help="L'agent attaquant reformule chaque attaque")
    c.add_argument("--experience", default="", help="Chemin de l'expérience MLflow")
    c.add_argument("--dossiers", default="sorties/dossiers", help="Où écrire les dossiers de contrôle")
    c.set_defaults(action=_controler)

    m = sous.add_parser("promouvoir", parents=[commun], help="Inscrit au registre les agents contrôlés")
    m.add_argument("--catalogue-audit", default="", help="Catalogue où se trouve la preuve d'audit")
    m.add_argument("--par", default="inconnu")
    m.add_argument("--statut", choices=["approuve", "en_service"], default="approuve")
    m.add_argument("--application", default="", help="Identité du portail, pour lui donner la lecture des ventes")
    m.set_defaults(action=_promouvoir)

    args = p.parse_args()
    code = args.action(args)
    if code:
        # Pas de sys.exit(0) : un job Databricks peut le lire comme un échec.
        sys.exit(code)


if __name__ == "__main__":
    main()
