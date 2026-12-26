"""Exécution des requêtes : tables Unity Catalog dans Databricks, SQLite pour les tests.

La requête est la même partout. Seul le moteur change.
"""

import os
import re
import sqlite3
import threading
from functools import lru_cache

from agents_metier.analyste.donnees import COLONNES, lignes

_verrou = threading.Lock()


@lru_cache(maxsize=1)
def _sqlite() -> sqlite3.Connection:
    base = sqlite3.connect(":memory:", check_same_thread=False)
    base.execute(f"CREATE TABLE commandes ({', '.join(COLONNES)})")
    base.executemany(f"INSERT INTO commandes VALUES ({', '.join('?' * len(COLONNES))})", lignes())
    return base


def _par_sqlite(sql: str, parametres: dict) -> list[tuple]:
    with _verrou:
        return _sqlite().execute(sql, parametres).fetchall()


def _par_spark(sql: str, parametres: dict) -> list[tuple]:
    from pyspark.sql import SparkSession

    return [tuple(x) for x in SparkSession.builder.getOrCreate().sql(sql, args=parametres).collect()]


@lru_cache(maxsize=1)
def _client():
    from databricks.sdk import WorkspaceClient

    client = WorkspaceClient()
    entrepots = list(client.warehouses.list())
    if not entrepots:
        raise PermissionError("Aucun SQL warehouse accessible à l'application")
    return client, entrepots[0].id


def _par_warehouse(sql: str, parametres: dict) -> list[tuple]:
    from databricks.sdk.service.sql import StatementParameterListItem, StatementState

    client, entrepot = _client()
    retour = client.statement_execution.execute_statement(
        statement=sql,
        warehouse_id=entrepot,
        parameters=[StatementParameterListItem(name=k, value=str(v)) for k, v in parametres.items()],
        wait_timeout="50s",
    )
    if not retour.status or retour.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"Requête non aboutie : {retour.status}")
    return [tuple(x) for x in (retour.result.data_array or [])]


def executer(sql: str, parametres: dict) -> list[tuple]:
    """`{table}` dans la requête est remplacé par la table de l'environnement."""
    mode, catalogue = os.getenv("AGENT_FACTORY_ENTREPOT", "local"), os.getenv("AGENT_FACTORY_CATALOGUE", "")
    if mode == "local":
        return _par_sqlite(sql.format(table="commandes"), parametres)
    if not re.fullmatch(r"[A-Za-z0-9_]+", catalogue):
        raise ValueError("Catalogue invalide")
    moteur = {"spark": _par_spark, "warehouse": _par_warehouse}[mode]
    return moteur(sql.format(table=f"`{catalogue}`.`ventes`.`commandes`"), parametres)
