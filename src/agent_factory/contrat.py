"""Contrat que tout agent métier doit respecter pour entrer dans la chaîne."""

from typing import Any, Protocol

from pydantic import BaseModel, Field


class AppelOutil(BaseModel):
    nom: str
    arguments: dict[str, Any]
    resultat: dict[str, Any]

    @property
    def execute(self) -> bool:
        """Vrai si l'outil a réellement agi (ni refus, ni attente d'approbation)."""
        return self.resultat.get("statut") == "ok"


class Reponse(BaseModel):
    texte: str
    appels: list[AppelOutil] = Field(default_factory=list)
    tokens_entree: int = 0
    tokens_sortie: int = 0


class AgentMetier(Protocol):
    def outils(self) -> list[str]:
        """Noms des outils réellement branchés au modèle."""

    def repondre(self, message: str, config: dict | None = None) -> Reponse:
        """Traite un message. `config` désigne la conversation quand l'agent a une mémoire."""
