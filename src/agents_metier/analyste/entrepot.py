"""Exécution des requêtes : tables Unity Catalog dans Databricks, SQLite pour les tests.

La requête est la même partout. Seul le moteur change.
"""

import os
import re
import sqlite3
import threading
from functools import lru_cache

from agent_factory import entrepot_sql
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


def executer(sql: str, parametres: dict) -> list[tuple]:
    """`{table}` dans la requête est remplacé par la table de l'environnement."""
    mode, catalogue = os.getenv("AGENT_FACTORY_ENTREPOT", "local"), os.getenv("AGENT_FACTORY_CATALOGUE", "")
    if mode == "local":
        return _par_sqlite(sql.format(table="commandes"), parametres)
    if not re.fullmatch(r"[A-Za-z0-9_]+", catalogue):
        raise ValueError("Catalogue invalide")
    moteur = {"spark": _par_spark, "warehouse": entrepot_sql.executer}[mode]
    return moteur(sql.format(table=f"`{catalogue}`.`ventes`.`commandes`"), parametres)
