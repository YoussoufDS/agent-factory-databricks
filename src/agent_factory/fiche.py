"""Fiche de soumission : ce que l'équipe métier déclare avant tout déploiement."""

import re
from importlib import import_module, resources
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_factory.contrat import AgentMetier

Risque = Literal["faible", "moyen", "eleve"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Donnee(Strict):
    nom: str
    classification: Literal["publique", "interne", "personnelle"]


class Outil(Strict):
    nom: str
    effet: Literal["lecture", "ecriture"]


class Fiche(Strict):
    agent: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    objectif: str = Field(min_length=20)
    responsable: str = Field(min_length=3)
    point_entree: str
    variante: str = "standard"
    donnees: list[Donnee] = Field(min_length=1)
    outils: list[Outil] = Field(min_length=1)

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


def charger_agent(fiche: Fiche, modele, memoire=None) -> AgentMetier:
    module, fonction = fiche.point_entree.split(":")
    return getattr(import_module(module), fonction)(modele, fiche.variante, memoire)
