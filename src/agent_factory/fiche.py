"""Fiche de soumission : ce que l'équipe métier déclare avant tout déploiement."""

import re
from importlib import import_module, resources
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

Risque = Literal["faible", "moyen", "eleve"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Donnee(Strict):
    nom: str
    classification: Literal["publique", "interne", "personnelle"]


class Limite(Strict):
    """Limite sur un argument, imposée par la plateforme à chaque appel."""

    argument: str
    maximum: float
    unite: Literal["$", "jours"]


class Outil(Strict):
    nom: str
    effet: Literal["lecture", "ecriture"]
    limite: Limite | None = None
    maximum_par_conversation: int | None = Field(default=None, ge=1)


class Fiche(Strict):
    agent: str = Field(pattern=r"^[a-z][a-z0-9_]{1,40}$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    objectif: str = Field(min_length=20)
    responsable: str = Field(min_length=3)
    point_entree: str
    variante: str = "standard"
    donnees: list[Donnee] = Field(min_length=1)
    outils: list[Outil] = Field(min_length=1)
    information_usager: str = Field(min_length=10, description="Comment l'usager sait qu'il parle à une IA")
    conservation: str = Field(min_length=10, description="Combien de temps les échanges sont gardés")

    @field_validator("point_entree")
    @classmethod
    def _dans_agents_metier(cls, valeur: str) -> str:
        # Empêche une fiche de faire importer n'importe quel module Python.
        if not re.fullmatch(r"agents_metier(\.[a-z_][a-z0-9_]*)+:[a-z_][a-z0-9_]*", valeur):
            raise ValueError("doit avoir la forme agents_metier.<agent>.<module>:<fonction>")
        return valeur


def calculer_risque(fiche: Fiche) -> Risque:
    """Le risque est calculé, jamais déclaré par l'équipe qui soumet."""
    classes = {d.classification for d in fiche.donnees}
    if "personnelle" in classes or any(o.effet == "ecriture" for o in fiche.outils):
        return "eleve"
    return "moyen" if "interne" in classes else "faible"


def lire_yaml(agent: str, fichier: str):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", agent) or not re.fullmatch(r"[a-z0-9_]+\.yml", fichier):
        raise ValueError("Nom d'agent ou de fichier invalide")
    texte = resources.files(f"agents_metier.{agent}").joinpath(fichier).read_text(encoding="utf-8")
    return yaml.safe_load(texte)


def agents_disponibles() -> list[str]:
    """Un dossier avec une fiche.yml suffit : ajouter un agent ne demande aucun changement à la plateforme."""
    dossiers = resources.files("agents_metier").iterdir()
    return sorted(d.name for d in dossiers if d.is_dir() and d.joinpath("fiche.yml").is_file())


def fichier_existe(agent: str, fichier: str) -> bool:
    return resources.files(f"agents_metier.{agent}").joinpath(fichier).is_file()


def charger_agent(fiche: Fiche, modele, memoire=None):
    """L'équipe métier fournit une définition. La plateforme construit l'agent et ses garde-fous."""
    from agent_factory.moteur import Agent

    module, fonction = fiche.point_entree.split(":")
    return Agent(modele, fiche, getattr(import_module(module), fonction)(fiche.variante), memoire)
