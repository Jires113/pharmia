"""Interfaces déclarées par le domaine, satisfaites par l'infrastructure (inversion des dépendances)."""

from typing import Protocol

from app.domaine.entites import Extrait, Reponse


class RechercheExtraits(Protocol):
    def rechercher(self, question: str, medicament_id: int | None, limite: int) -> list[Extrait]: ...


class GenerateurReponse(Protocol):
    def generer(self, question: str, extraits: list[Extrait], contexte: list[dict]) -> Reponse: ...


class JugeFiche(Protocol):
    def examiner(self, fiche: dict) -> list[str]:
        """Renvoie la liste des incohérences relevées (vide si la fiche est cohérente)."""
        ...


class LecteurImage(Protocol):
    def lire(self, image: bytes, type_media: str) -> dict:
        """Renvoie {nom, dosage, numero_lot, date_peremption, code_barres}."""
        ...
