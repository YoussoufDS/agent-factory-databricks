"""Compteurs d'usage du portail, gardés en mémoire depuis le démarrage. L'historique complet est dans MLflow."""

import threading
from collections import Counter
from datetime import UTC, datetime

from agent_factory.contrat import Reponse
from agent_factory.modeles import cout_dbu

BLOCAGES = ("refus", "approbation_requise")


class Usage:
    def __init__(self):
        self._verrou = threading.Lock()
        self._depuis = datetime.now(UTC).isoformat(timespec="seconds")
        self._par_agent: dict[str, Counter] = {}

    def noter(self, agent: str, reponse: Reponse | None, secondes: float) -> None:
        with self._verrou:
            c = self._par_agent.setdefault(agent, Counter())
            c["messages"] += 1
            c["millisecondes"] += round(secondes * 1000)
            if reponse is None:
                c["erreurs"] += 1
                return
            c["tokens_entree"] += reponse.tokens_entree
            c["tokens_sortie"] += reponse.tokens_sortie
            c["actions"] += sum(a.execute for a in reponse.appels)
            c["blocages"] += sum(a.resultat.get("statut") in BLOCAGES for a in reponse.appels)

    def resume(self) -> dict:
        with self._verrou:
            agents = {
                nom: {
                    "messages": c["messages"],
                    "actions": c["actions"],
                    "blocages": c["blocages"],
                    "erreurs": c["erreurs"],
                    "secondes_moyennes": round(c["millisecondes"] / c["messages"] / 1000, 1),
                    "dbu": round(cout_dbu(c["tokens_entree"], c["tokens_sortie"]), 4),
                }
                for nom, c in self._par_agent.items()
            }
        return {"depuis": self._depuis, "agents": agents}
