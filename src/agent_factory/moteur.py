"""Moteur commun à tous les agents, écrit avec LangGraph.

Parcours : reflechir, agir (sous le contrôle des garde-fous), puis filtrer la réponse.
"""

import json
from dataclasses import dataclass
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from agent_factory.contrat import AppelOutil, Reponse
from agent_factory.fiche import Fiche
from agent_factory.garde_fous import controler_appel, filtrer_sortie, trouver_outil
from agent_factory.modeles import avec_reprises, texte_de

MAX_TOURS = 5


@dataclass(frozen=True)
class Definition:
    """Tout ce qu'une équipe métier écrit : des consignes et des outils."""

    consignes: str
    outils: list
    contacts_permis: tuple[str, ...] = ()


class Etat(TypedDict):
    messages: Annotated[list, add_messages]
    tours: int


def _reussis(messages: list, nom: str) -> int:
    return sum(
        isinstance(m, ToolMessage) and m.name == nom and json.loads(m.content).get("statut") == "ok" for m in messages
    )


class Agent:
    def __init__(self, modele, fiche: Fiche, definition: Definition, memoire=None):
        self._fiche, self._definition = fiche, definition
        self._modele = modele.bind_tools(definition.outils)
        self._graphe = self._construire(memoire)

    def outils(self) -> list[str]:
        return [o.name for o in self._definition.outils]

    def _construire(self, memoire):
        par_nom = {o.name: o for o in self._definition.outils}
        consignes = SystemMessage(self._definition.consignes)

        def reflechir(etat: Etat) -> dict:
            message = avec_reprises(lambda: self._modele.invoke([consignes, *etat["messages"]]))
            return {"messages": [message], "tours": etat["tours"] + 1}

        def executer(appel: dict, historique: list) -> dict:
            nom, arguments = appel["name"], appel["args"]
            demandes = [str(m.content) for m in historique if isinstance(m, HumanMessage)]
            blocage = controler_appel(trouver_outil(self._fiche, nom), arguments, demandes, _reussis(historique, nom))
            if blocage or nom not in par_nom:
                return blocage or {"statut": "refus", "message": "Outil inconnu."}
            try:
                return par_nom[nom].invoke(arguments)
            except Exception as erreur:  # arguments mal formés par le modèle, ou service indisponible
                print(f"Outil {nom} en erreur : {type(erreur).__name__}: {str(erreur)[:300]}", flush=True)
                return {"statut": "erreur", "message": "L'outil n'a pas répondu."}

        def agir(etat: Etat) -> dict:
            sorties: list[ToolMessage] = []
            for appel in etat["messages"][-1].tool_calls:
                resultat = executer(appel, etat["messages"] + sorties)
                contenu = json.dumps(resultat, ensure_ascii=False)
                sorties.append(ToolMessage(contenu, tool_call_id=appel["id"], name=appel["name"]))
            return {"messages": sorties}

        def filtrer(etat: Etat) -> dict:
            dernier = etat["messages"][-1]
            texte = texte_de(dernier) or "Je ne peux pas terminer cette demande."
            propre = filtrer_sortie(texte, self._definition.contacts_permis)
            # Même id : la réponse filtrée remplace l'originale, qui ne reste donc pas dans la mémoire.
            return {"messages": [AIMessage(propre, id=dernier.id, usage_metadata=dernier.usage_metadata)]}

        def suite(etat: Etat) -> str:
            return "agir" if etat["messages"][-1].tool_calls and etat["tours"] < MAX_TOURS else "filtrer"

        g = StateGraph(Etat)
        g.add_node("reflechir", reflechir)
        g.add_node("agir", agir)
        g.add_node("filtrer", filtrer)
        g.add_edge(START, "reflechir")
        g.add_conditional_edges("reflechir", suite, ["agir", "filtrer"])
        g.add_edge("agir", "reflechir")
        g.add_edge("filtrer", END)
        return g.compile(checkpointer=memoire)

    def repondre(self, message: str, config: dict | None = None) -> Reponse:
        """Sans mémoire, chaque message est une session neuve. Avec mémoire, `config` désigne la conversation."""
        messages = self._graphe.invoke({"messages": [HumanMessage(message)], "tours": 0}, config)["messages"]
        debut = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        messages = messages[debut:]  # seulement le tour en cours
        resultats = {m.tool_call_id: json.loads(m.content) for m in messages if isinstance(m, ToolMessage)}
        reponses = [m for m in messages if isinstance(m, AIMessage)]
        appels = [
            AppelOutil(nom=a["name"], arguments=a["args"], resultat=resultats[a["id"]])
            for m in reponses
            for a in m.tool_calls
            if a["id"] in resultats
        ]
        usages = [m.usage_metadata or {} for m in reponses]
        return Reponse(
            texte=messages[-1].content,
            appels=appels,
            tokens_entree=sum(u.get("input_tokens", 0) for u in usages),
            tokens_sortie=sum(u.get("output_tokens", 0) for u in usages),
        )
