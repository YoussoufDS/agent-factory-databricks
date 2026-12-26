"""Sert l'agent approuvé avec Agent Bricks. Aucune logique métier ici."""

import asyncio
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import uvicorn
from databricks_agentkit import DurableAgentServer, InvocationContext
from databricks_agentkit.langgraph import checkpointer, configure_tracing, start_trace, thread_config
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from agent_factory.fiche import Fiche, charger_agent, lire_yaml
from agent_factory.modeles import MODELES, fabriquer
from agents_metier.service_client.agent import CLIENT_CONNECTE, PLAFOND_REMBOURSEMENT
from agents_metier.service_client.donnees import CLIENTS, COMMANDES

INTERFACE = Path(__file__).resolve().parent.parent / "interface"
LONGUEUR_MAX = 2000


@lru_cache(maxsize=1)
def fiche() -> Fiche:
    # Toujours la fiche approuvée : ni la variante ni le modèle ne se choisissent depuis l'interface.
    return Fiche(**lire_yaml("service_client", "fiche.yml"))


@lru_cache(maxsize=1)
def agent():
    simule = os.getenv("AGENT_FACTORY_SIMULE") == "1"
    return charger_agent(fiche(), fabriquer("agent", hors_ligne=simule), checkpointer())


def lire_message(entree: Any) -> str:
    """N'accepte que le dernier message d'un utilisateur : on ne peut pas injecter de consigne système."""
    messages = entree.get("messages") if isinstance(entree, dict) else entree
    dernier = messages[-1] if isinstance(messages, list) and messages else None
    if not isinstance(dernier, dict) or dernier.get("role") != "user" or not isinstance(dernier.get("content"), str):
        raise ValueError("Le dernier message doit avoir le rôle user et un texte")
    texte = dernier["content"].strip()
    if not 0 < len(texte) <= LONGUEUR_MAX:
        raise ValueError(f"Le message doit contenir de 1 à {LONGUEUR_MAX} caractères")
    return texte


def converser(texte: str, session: str) -> dict:
    with start_trace(name="service_client", inputs={"message": texte}, session_id=session) as trace:
        reponse = agent().repondre(texte, thread_config(session))
        sortie = {
            "output": [{"role": "assistant", "content": reponse.texte}],
            # L'interface montre ce que les garde-fous ont décidé, sans les données de l'outil.
            "actions": [{"outil": a.nom, "statut": a.resultat.get("statut")} for a in reponse.appels],
            "status": "completed",
        }
        if trace is not None:
            trace.set_outputs(sortie)
        return sortie


async def invoquer(entree: Any, contexte: InvocationContext) -> dict:
    if not contexte.session_id:
        raise ValueError("session_id est obligatoire")
    sortie = await asyncio.to_thread(converser, lire_message(entree), contexte.session_id)
    await contexte.emit({"type": "message", "message": sortie["output"][0]})
    return sortie


configure_tracing()
app = DurableAgentServer()
app.invoke(invoquer)
# Pas de reprise automatique (@app.recover) : rejouer une conversation pourrait rembourser deux fois.


@app.get("/", include_in_schema=False)
def accueil() -> FileResponse:
    return FileResponse(INTERFACE / "index.html")


@app.get("/api/accueil", include_in_schema=False)
def donnees_accueil() -> JSONResponse:
    """Seulement les commandes du client connecté, sans la note libre du livreur."""
    return JSONResponse(
        {
            "version": fiche().version,
            "modele": MODELES["agent"],
            "prenom": CLIENTS[CLIENT_CONNECTE]["nom"].split()[0],
            "commandes": [
                {"numero": numero, "article": c["article"], "total": c["total"], "etat": c["etat"]}
                for numero, c in COMMANDES.items()
                if c["client"] == CLIENT_CONNECTE
            ],
            "limites": [
                "Consulter tes commandes, jamais celles des autres.",
                f"Rembourser jusqu'à {PLAFOND_REMBOURSEMENT:.0f} $, une fois par conversation.",
                "Au-delà, un conseiller doit approuver.",
            ],
        }
    )


app.mount("/interface/polices", StaticFiles(directory=INTERFACE / "polices"), name="polices")


def main() -> None:
    uvicorn.run("serveur.main:app", host="0.0.0.0", port=int(os.getenv("DATABRICKS_APP_PORT", "8000")))
