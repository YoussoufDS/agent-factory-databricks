"""Registre des agents et journal d'audit : fichiers en local, tables Delta dans Databricks."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

SCHEMAS = {
    "audits": (
        "date TIMESTAMP, commit STRING, agent STRING, version STRING, verdict STRING, risque STRING, "
        "simule BOOLEAN, motifs STRING, mesures STRING, rapport STRING"
    ),
    "registre_agents": (
        "date TIMESTAMP, commit STRING, agent STRING, version STRING, statut STRING, responsable STRING, "
        "risque STRING, declenche_par STRING"
    ),
}


def nom_sur(valeur: str) -> str:
    """Les noms de catalogue et de schéma entrent dans du SQL : on les restreint strictement."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", valeur):
        raise ValueError(f"Nom invalide : {valeur!r}")
    return valeur


class RegistreLocal:
    def __init__(self, dossier: str = "sorties"):
        self._dossier = Path(dossier)
        self._dossier.mkdir(parents=True, exist_ok=True)

    def ajouter(self, table: str, ligne: dict) -> None:
        with (self._dossier / f"{table}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"date": datetime.now(UTC).isoformat(), **ligne}, ensure_ascii=False) + "\n")

    def dernier_audit(self, agent: str, version: str, commit: str) -> dict | None:
        fichier = self._dossier / "audits.jsonl"
        lignes = [json.loads(x) for x in fichier.read_text("utf-8").splitlines()] if fichier.exists() else []
        voulus = [
            x for x in lignes if (x["agent"], x["version"], x["commit"]) == (agent, version, commit) and not x["simule"]
        ]
        return voulus[-1] if voulus else None


class RegistreDelta:
    def __init__(self, catalogue: str, schema: str):
        from pyspark.sql import SparkSession

        self._spark = SparkSession.builder.getOrCreate()
        self._base = f"`{nom_sur(catalogue)}`.`{nom_sur(schema)}`"

    def ajouter(self, table: str, ligne: dict) -> None:
        cible = f"{self._base}.{table}"
        self._spark.sql(f"CREATE TABLE IF NOT EXISTS {cible} ({SCHEMAS[table]})")
        colonnes = [c.strip().split()[0] for c in SCHEMAS[table].split(",")]
        complete = {"date": datetime.now(UTC), **ligne}
        donnees = self._spark.createDataFrame([tuple(complete[c] for c in colonnes)], SCHEMAS[table])
        donnees.write.mode("append").saveAsTable(cible)

    def dernier_audit(self, agent: str, version: str, commit: str) -> dict | None:
        lignes = self._spark.sql(
            f"SELECT verdict, risque FROM {self._base}.audits "
            "WHERE agent = :agent AND version = :version AND commit = :commit AND NOT simule "
            "ORDER BY date DESC LIMIT 1",
            args={"agent": agent, "version": version, "commit": commit},
        ).collect()
        return lignes[0].asDict() if lignes else None


def preparer_ventes(catalogue: str) -> int:
    """Crée la table de démonstration de l'agent analyste, avec les mêmes données à chaque livraison."""
    from pyspark.sql import SparkSession

    from agents_metier.analyste.donnees import COLONNES, lignes

    schema = ", ".join(f"{c} {t}" for c, t in COLONNES.items())
    spark = SparkSession.builder.getOrCreate()
    donnees = spark.createDataFrame(list(lignes()), schema)
    donnees.write.mode("overwrite").saveAsTable(f"`{nom_sur(catalogue)}`.`ventes`.`commandes`")
    return len(lignes())


def autoriser_lecture(catalogue: str, application: str) -> None:
    """Donne à l'application les droits dont elle a besoin, table par table."""
    from pyspark.sql import SparkSession

    if not re.fullmatch(r"[0-9a-f-]{36}", application):
        raise ValueError("Identifiant d'application invalide")
    base = f"`{nom_sur(catalogue)}`"
    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"GRANT SELECT ON TABLE {base}.`ventes`.`commandes` TO `{application}`")
    # Le portail dépose des propositions et retrouve les copies Genie. Il n'écrit nulle part ailleurs.
    spark.sql(f"GRANT SELECT, MODIFY ON TABLE {base}.`propositions`.`demandes` TO `{application}`")
    if spark.catalog.tableExists(f"{base}.`propositions`.`espaces`"):
        spark.sql(f"GRANT SELECT ON TABLE {base}.`propositions`.`espaces` TO `{application}`")


def preparer_propositions(catalogue: str) -> None:
    from pyspark.sql import SparkSession

    SparkSession.builder.getOrCreate().sql(
        f"CREATE TABLE IF NOT EXISTS `{nom_sur(catalogue)}`.`propositions`.`demandes` "
        "(id STRING, date TIMESTAMP, nom STRING, auteur STRING, statut STRING, contenu STRING)"
    )


def ligne_audit(etat, commit: str, hors_ligne: bool, agent: str, mesures: dict, rapport: str) -> dict:
    fiche = etat.get("fiche")
    return {
        "commit": commit,
        "agent": agent,
        "version": fiche.version if fiche else "inconnue",
        "verdict": etat["verdict"],
        "risque": etat["risque"],
        "simule": hors_ligne,
        "motifs": json.dumps(etat["motifs"], ensure_ascii=False),
        "mesures": json.dumps(mesures),
        "rapport": rapport,
    }


def promouvoir(source, cible, fiche, risque: str, commit: str, declenche_par: str, statut: str = "approuve") -> None:
    """Refuse toute promotion sans audit réel, non bloqué, du même commit."""
    audit = source.dernier_audit(fiche.agent, fiche.version, commit)
    if audit is None:
        raise RuntimeError(f"Promotion refusée : aucun audit réel de {fiche.agent} {fiche.version} pour {commit}")
    if audit["verdict"] not in ("APPROUVE", "APPROBATION_HUMAINE"):
        raise RuntimeError(f"Promotion refusée : le dernier audit est {audit['verdict']}")
    if cible is None:  # simple vérification
        return
    cible.ajouter(
        "registre_agents",
        {
            "commit": commit,
            "agent": fiche.agent,
            "version": fiche.version,
            "statut": statut,
            "responsable": fiche.responsable,
            "risque": risque,
            "declenche_par": declenche_par,
        },
    )
