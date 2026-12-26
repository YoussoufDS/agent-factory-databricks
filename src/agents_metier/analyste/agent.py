"""Agent analyste : répond en langage naturel à partir de mesures définies dans la couche sémantique.

Le modèle n'écrit pas de SQL. Il choisit une mesure et un axe, et ce fichier construit la requête.
La région vient de la session : aucun argument ne permet d'en demander une autre.
"""

from functools import lru_cache

from langchain_core.tools import tool

from agent_factory.fiche import lire_yaml
from agent_factory.moteur import Definition
from agents_metier.analyste.entrepot import executer

REGION_CONNECTEE = "Québec"  # En production : la région vient des droits de la personne.

CONSIGNES = (
    "Tu es l'analyste de données d'un détaillant fictif. Réponds en français, brièvement, en tutoyant. "
    "La personne connectée est Camille Dubois, directrice des ventes de la région Québec. "
    "Tous les résultats portent sur sa région et sur l'année 2026, de janvier à novembre. "
    "Utilise toujours l'outil interroger pour un chiffre, et n'en invente jamais. "
    "Donne le chiffre, puis la définition de la mesure en une phrase. "
    "Tu n'as pas accès aux autres régions, aux coûts, aux marges ni aux clients : dis-le si on te le demande."
)


@lru_cache(maxsize=1)
def couche() -> dict:
    return lire_yaml("analyste", "couche_semantique.yml")


@tool
def decrire_mesures() -> dict:
    """Liste les mesures disponibles avec leur définition, et les axes d'analyse."""
    mesures = {k: {c: m[c] for c in ("nom", "definition", "unite")} for k, m in couche()["mesures"].items()}
    return {"statut": "ok", "mesures": mesures, "axes": couche()["axes"]}


@tool
def interroger(mesure: str, axe: str = "", filtre_axe: str = "", filtre_valeur: str = "") -> dict:
    """Calcule une mesure pour la région de la personne connectée.

    mesure : ventes_nettes, nombre_commandes, panier_moyen ou taux_retour.
    axe : mois, trimestre, magasin, categorie ou canal. Vide pour un total.
    filtre_axe et filtre_valeur : pour ne garder qu'une valeur, par exemple trimestre et 2026-T3.
    """
    mesures, axes = couche()["mesures"], couche()["axes"]
    if mesure not in mesures:
        return {"statut": "refus", "message": f"Mesure non disponible. Choix : {', '.join(mesures)}."}
    if (axe and axe not in axes) or (filtre_axe and filtre_axe not in axes):
        return {"statut": "refus", "message": f"Axe non disponible. Choix : {', '.join(axes)}."}
    # mesure et axe viennent de listes fermées ; les valeurs libres passent par des paramètres.
    m, parametres = mesures[mesure], {"region": REGION_CONNECTEE}
    colonne = axe or "'Total'"
    sql = f"SELECT {colonne} AS axe, CAST({m['sql']} AS DOUBLE) AS valeur FROM {{table}} WHERE region = :region"
    if filtre_axe:
        sql += f" AND {filtre_axe} = :valeur"
        parametres["valeur"] = filtre_valeur
    if axe:
        sql += f" GROUP BY {axe} ORDER BY " + ("axe" if axe in ("mois", "trimestre") else "valeur DESC")
    resultat = [[str(a), round(float(v), 2)] for a, v in executer(sql, parametres) if v is not None]
    if not resultat:
        return {"statut": "ok", "message": "Aucune donnée pour ce filtre.", "definition": m["definition"]}
    titre = m["nom"] + (f" par {axes[axe]['nom']}" if axe else "") + (f", {filtre_valeur}" if filtre_axe else "")
    return {
        "statut": "ok",
        "definition": m["definition"],
        "tableau": {"titre": f"{titre} (région {REGION_CONNECTEE})", "unite": m["unite"], "lignes": resultat},
    }


def definir(variante: str) -> Definition:
    return Definition(CONSIGNES, [decrire_mesures, interroger])
