"""Objets du domaine. Aucune dépendance technique (ni base, ni fournisseur d'IA)."""

from dataclasses import dataclass, field
from enum import Enum

AVERTISSEMENT = (
    "Information issue de fiches validées par des professionnels de santé. Elle ne remplace pas "
    "l'avis d'un pharmacien ou d'un médecin."
)


class Role(str, Enum):
    USAGER = "USAGER"
    PRO = "PRO"
    ADMIN = "ADMIN"


class EtatProposition(str, Enum):
    EN_VALIDATION = "EN_VALIDATION"
    PUBLIEE = "PUBLIEE"
    REJETEE = "REJETEE"


class EtatMedicament(str, Enum):
    PUBLIEE = "PUBLIEE"
    DEPRECIEE = "DEPRECIEE"


class SensAvis(str, Enum):
    FAVORABLE = "FAVORABLE"
    AMENDEMENT = "AMENDEMENT"
    DEFAVORABLE = "DEFAVORABLE"


class Verdict(str, Enum):
    CONFORME = "CONFORME"
    DOUTEUX = "DOUTEUX"
    DEPRECIE = "DEPRECIE"
    INDETERMINE = "INDETERMINE"


class StatutReponse(str, Enum):
    SOURCEE = "SOURCEE"
    SANS_SOURCE = "SANS_SOURCE"
    ORIENTATION = "ORIENTATION"
    DEPRECIE = "DEPRECIE"


RUBRIQUES = ["usages", "posologie", "effets_secondaires", "contre_indications", "interactions"]


@dataclass
class Extrait:
    """Passage d'une fiche validée : seule matière autorisée pour répondre."""

    medicament_id: int
    medicament: str
    rubrique: str
    texte: str
    sur_ordonnance: bool = False
    deprecie: bool = False
    score: float = 0.0

    @property
    def reference(self) -> str:
        return f"{self.medicament_id}:{self.rubrique}"


@dataclass
class Reponse:
    texte: str
    sources: list[str] = field(default_factory=list)
    statut: StatutReponse = StatutReponse.SOURCEE
    avertissement: str = AVERTISSEMENT

    def est_presentable(self) -> bool:
        return bool(self.sources) and self.statut == StatutReponse.SOURCEE

    @classmethod
    def sans_source(cls) -> "Reponse":
        return cls(
            "Je n'ai trouvé aucune fiche validée pour répondre. Je préfère ne rien inventer : "
            "demandez conseil à un pharmacien.",
            statut=StatutReponse.SANS_SOURCE,
        )

    @classmethod
    def orientation(cls) -> "Reponse":
        return cls(
            "Cette question relève d'un diagnostic, d'un public à risque ou d'un médicament sur "
            "ordonnance. Consultez un professionnel de santé.",
            statut=StatutReponse.ORIENTATION,
        )
