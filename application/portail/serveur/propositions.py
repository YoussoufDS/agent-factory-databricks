"""Dépôt des propositions d'agents, dans une table Unity Catalog. En local, elles restent en mémoire."""

import os
import uuid
from datetime import UTC, datetime

from agent_factory.entrepot_sql import executer
from agent_factory.propositions import Proposition
from agent_factory.registre import nom_sur

A_EXAMINER, MAX_EN_ATTENTE = "a_examiner", 20
_locales: list[dict] = []


class TropDeDemandes(Exception):
    pass


def _table() -> str:
    return f"`{nom_sur(os.environ['AGENT_FACTORY_CATALOGUE'])}`.`propositions`.`demandes`"


def _local() -> bool:
    return os.getenv("AGENT_FACTORY_ENTREPOT", "local") == "local"


def lister() -> list[dict]:
    """Sans l'auteur ni le contenu : la page est visible par tous les usagers du portail."""
    if _local():
        return [{k: x[k] for k in ("nom", "date", "statut")} for x in reversed(_locales)]
    lignes = executer(f"SELECT nom, CAST(date AS STRING), statut FROM {_table()} ORDER BY date DESC LIMIT 20")
    return [{"nom": n, "date": d, "statut": s} for n, d, s in lignes]


def deposer(p: Proposition, auteur: str) -> str:
    numero = str(uuid.uuid4())
    if sum(x["statut"] == A_EXAMINER for x in lister()) >= MAX_EN_ATTENTE:
        raise TropDeDemandes("Trop de propositions en attente. Réessaie quand elles seront examinées.")
    if _local():
        date = datetime.now(UTC).isoformat(timespec="seconds")
        _locales.append({"nom": p.nom, "date": date, "statut": A_EXAMINER, "contenu": p.model_dump_json()})
        return numero
    executer(
        f"INSERT INTO {_table()} VALUES (:id, current_timestamp(), :nom, :auteur, :statut, :contenu)",
        {"id": numero, "nom": p.nom, "auteur": auteur, "statut": A_EXAMINER, "contenu": p.model_dump_json()},
    )
    return numero
