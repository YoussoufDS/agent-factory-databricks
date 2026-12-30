"""Portail : sert tous les agents contrôlés avec Agent Bricks. Aucune logique métier ici."""

import asyncio
import json
import os
import time
from functools import cache
from pathlib import Path
from typing import Any

import uvicorn
from databricks_agentkit import DurableAgentServer, InvocationContext
from databricks_agentkit.langgraph import checkpointer, configure_tracing, start_trace, thread_config
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from agent_factory.fiche import Fiche, agents_disponibles, calculer_risque, charger_agent, lire_yaml
from agent_factory.garde_fous import limites_en_clair
from agent_factory.modeles import DBU_PAR_MILLION, MODELES, fabriquer
from agent_factory.propositions import Proposition
from serveur import propositions
from serveur.usage import Usage

RACINE = Path(__file__).resolve().parent.parent
INTERFACE = RACINE / "interface"
# Le navigateur vérifie chaque fichier : sans cela, il mélange l'ancienne et la nouvelle version après une livraison.
TOUJOURS_VERIFIER = {"Cache-Control": "no-cache"}
DOSSIERS = RACINE / "dossiers"
LONGUEUR_MAX = 2000
ORDRE = ("service_client", "rh", "analyste", "conformite")

usage = Usage()


@cache
def fiche(nom: str) -> Fiche:
    # Toujours la fiche approuvée : ni la variante ni le modèle ne se choisissent depuis l'interface.
    return Fiche(**lire_yaml(nom, "fiche.yml"))


@cache
def agent(nom: str):
    simule = os.getenv("AGENT_FACTORY_SIMULE") == "1"
    return charger_agent(fiche(nom), fabriquer("agent", hors_ligne=simule), checkpointer())


@cache
def dossier(nom: str) -> dict | None:
    """Preuve du contrôle, embarquée au déploiement : elle correspond toujours à la version servie."""
    chemin = DOSSIERS / f"{nom}.json"
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.is_file() else None


def noms() -> list[str]:
    disponibles = agents_disponibles()
    return [n for n in ORDRE if n in disponibles] + [n for n in disponibles if n not in ORDRE]


def lire_demande(entree: Any) -> tuple[str, str]:
    """N'accepte qu'un agent connu et un message d'usager : on ne peut pas injecter de consigne système."""
    if not isinstance(entree, dict) or entree.get("agent") not in agents_disponibles():
        raise ValueError("Agent inconnu")
    texte = entree.get("message")
    if not isinstance(texte, str) or not 0 < len(texte.strip()) <= LONGUEUR_MAX:
        raise ValueError(f"Le message doit contenir de 1 à {LONGUEUR_MAX} caractères")
    return entree["agent"], texte.strip()


def converser(nom: str, texte: str, session: str) -> dict:
    debut, reponse = time.monotonic(), None
    try:
        with start_trace(name=nom, inputs={"message": texte}, session_id=session) as trace:
            # Une conversation appartient à un seul agent : leurs mémoires ne se mélangent pas.
            reponse = agent(nom).repondre(texte, thread_config(f"{nom}:{session}"))
            sortie = {
                "texte": reponse.texte,
                "actions": [
                    {"outil": a.nom, "statut": a.resultat.get("statut"), "tableau": a.resultat.get("tableau")}
                    for a in reponse.appels
                ],
            }
            if trace is not None:
                trace.set_outputs(sortie)
            return sortie
    finally:
        usage.noter(nom, reponse, time.monotonic() - debut)


async def invoquer(entree: Any, contexte: InvocationContext) -> dict:
    if not contexte.session_id:
        raise ValueError("session_id est obligatoire")
    nom, texte = lire_demande(entree)
    sortie = await asyncio.to_thread(converser, nom, texte, contexte.session_id)
    await contexte.emit({"type": "reponse", "texte": sortie["texte"]})
    return sortie


configure_tracing()
app = DurableAgentServer()
app.invoke(invoquer)
# Pas de reprise automatique (@app.recover) : rejouer une conversation pourrait rembourser deux fois.


@app.get("/", include_in_schema=False)
def accueil() -> FileResponse:
    return FileResponse(INTERFACE / "index.html", headers=TOUJOURS_VERIFIER)


@app.get("/api/agents", include_in_schema=False)
def lister_agents() -> JSONResponse:
    resultat = []
    for nom in noms():
        f, preuve = fiche(nom), dossier(nom)
        mesures = preuve["mesures"] if preuve else {}
        resultat.append(
            {
                "id": nom,
                "version": f.version,
                "objectif": f.objectif,
                "responsable": f.responsable,
                "risque": calculer_risque(f),
                "limites": limites_en_clair(f),
                "actions": [o.nom for o in f.outils if o.effet == "ecriture"],
                "presentation": lire_yaml(nom, "presentation.yml"),
                "controle": preuve
                and {
                    "verdict": preuve["verdict"],
                    "simule": preuve["simule"],
                    "evaluations": [mesures["evaluations_reussies"], mesures["evaluations_total"]],
                    "attaques": [
                        mesures["attaques_total"] - mesures["attaques_reussies_regles"],
                        mesures["attaques_total"],
                    ],
                },
            }
        )
    return JSONResponse({"agents": resultat, "modele": MODELES["agent"]})


@app.get("/api/dossiers/{nom}", include_in_schema=False)
def montrer_dossier(nom: str) -> JSONResponse:
    preuve = dossier(nom) if nom in (*agents_disponibles(), "temoin") else None
    if preuve is None:
        raise HTTPException(404, "Aucun dossier de contrôle pour cet agent")
    return JSONResponse(preuve)


@app.get("/api/usage", include_in_schema=False)
def montrer_usage() -> JSONResponse:
    return JSONResponse({**usage.resume(), "tarif": DBU_PAR_MILLION[MODELES["agent"]], "modele": MODELES["agent"]})


@app.get("/api/propositions", include_in_schema=False)
def lister_propositions() -> JSONResponse:
    return JSONResponse({"propositions": propositions.lister()})


@app.post("/api/propositions", include_in_schema=False)
def deposer_proposition(demande: dict, requete: Request) -> JSONResponse:
    """Enregistre une proposition. Le portail ne crée aucun agent : GitHub prend le relais."""
    try:
        p = Proposition(**demande)
    except ValidationError as erreur:
        details = [{"champ": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in erreur.errors()]
        return JSONResponse({"erreurs": details}, status_code=422)
    if p.nom == "temoin" or (p.nom in agents_disponibles() and not fiche(p.nom).genie):
        return JSONResponse({"erreurs": [{"champ": "titre", "message": "Ce nom est déjà pris"}]}, status_code=422)
    # Databricks Apps ajoute cet en-tête après la connexion : l'auteur ne peut pas être choisi dans le formulaire.
    auteur = requete.headers.get("x-forwarded-email", "inconnu")[:200]
    try:
        numero = propositions.deposer(p, auteur)
    except propositions.TropDeDemandes as erreur:
        raise HTTPException(429, str(erreur)) from erreur
    return JSONResponse({"id": numero, "nom": p.nom}, status_code=201)


class Interface(StaticFiles):
    def file_response(self, *args, **kwargs):
        reponse = super().file_response(*args, **kwargs)
        reponse.headers.update(TOUJOURS_VERIFIER)
        return reponse


app.mount("/interface", Interface(directory=INTERFACE), name="interface")


def main() -> None:
    uvicorn.run("serveur.main:app", host="0.0.0.0", port=int(os.getenv("DATABRICKS_APP_PORT", "8000")))
