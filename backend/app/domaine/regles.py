"""Règles métier pures, testables sans base ni réseau."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from app.domaine.entites import SensAvis, Verdict

# --- Périmètre de l'automédication (UC-07 E2) ---

_HORS_PERIMETRE = [
    r"diagnosti", r"qu.?est.?ce que j.?ai", r"enceinte", r"grossesse", r"allait", r"nourrisson",
    r"\bbebe\b", r"surdos", r"suicid", r"convulsion", r"inconscient", r"douleur .*poitrine",
]


def normaliser(texte: str) -> str:
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()


def hors_perimetre(question: str) -> bool:
    q = normaliser(question)
    return any(re.search(m, q) for m in _HORS_PERIMETRE)


# --- Quota de questions (UC-07 E4 / UC-18) ---


def peut_interroger(questions_ce_mois: int, quota: int, abonne: bool, est_pro: bool) -> bool:
    return abonne or est_pro or questions_ce_mois < quota


# --- Validation par les pairs (UC-11) ---


def statuer_proposition(avis: list[SensAvis], quorum: int, nb_validateurs: int) -> str:
    """Renvoie PUBLIER, REJETER ou ATTENDRE."""
    favorables = avis.count(SensAvis.FAVORABLE)
    if favorables >= quorum:
        return "PUBLIER"
    restants = max(0, nb_validateurs - len(avis))
    if favorables + restants < quorum:  # quorum devenu inatteignable (E1)
        return "REJETER"
    return "ATTENDRE"


# --- Conformité (UC-08) ---


@dataclass
class Controle:
    intitule: str
    ok: bool | None  # None = non vérifiable
    detail: str


def verifier_conformite(
    connu: bool,
    deprecie: bool,
    lot_retire: bool,
    date_peremption: date | None,
    dosage_lu: str | None,
    dosage_fiche: str | None,
    aujourdhui: date,
) -> tuple[Verdict, list[Controle]]:
    controles: list[Controle] = []
    if date_peremption and date_peremption < aujourdhui:  # A2 : verdict sans référentiel
        controles.append(Controle("Péremption", False, f"Périmé depuis le {date_peremption:%d/%m/%Y}"))
        return Verdict.DEPRECIE, controles
    controles.append(Controle("Péremption", True if date_peremption else None,
                              f"Valide jusqu'au {date_peremption:%d/%m/%Y}" if date_peremption else "Date non fournie"))
    if not connu:  # E2
        controles.append(Controle("Catalogue", None, "Produit inconnu du catalogue validé"))
        return Verdict.DOUTEUX, controles
    if dosage_lu and dosage_fiche and _chiffres(dosage_lu) != _chiffres(dosage_fiche):  # E3
        controles.append(Controle("Dosage", False, f"Lu « {dosage_lu} », attendu « {dosage_fiche} »"))
        return Verdict.INDETERMINE, controles
    if deprecie:
        controles.append(Controle("Catalogue", False, "Médicament déprécié"))
        return Verdict.DEPRECIE, controles
    controles.append(Controle("Catalogue", True, "Fiche validée"))
    if lot_retire:  # A1
        controles.append(Controle("Lot", False, "Lot visé par une décision de retrait"))
        return Verdict.DEPRECIE, controles
    controles.append(Controle("Lot", True, "Aucun retrait connu pour ce lot"))
    return Verdict.CONFORME, controles


def _chiffres(dosage: str) -> str:
    return "".join(re.findall(r"[\d.,]+", dosage)).replace(",", ".")


CONDUITE = {
    Verdict.CONFORME: "Aucune alerte connue. Respectez la posologie de la fiche.",
    Verdict.DOUTEUX: "Produit inconnu : ne le consommez pas sans l'avis d'une officine.",
    Verdict.DEPRECIE: "Ne consommez pas ce produit. Rapportez-le à une pharmacie.",
    Verdict.INDETERMINE: "Informations contradictoires : reprenez une photo ou saisissez-les.",
}

# --- Mesures de qualité (UC-14/15/16) ---


def mesures(items: list[tuple[bool, bool | None]], seuil: int = 30) -> dict | None:
    """items = (réponse présentable, qualifiée correcte ?). Une réponse sans source = non trouvée."""
    if not any(c is not None for _, c in items):
        return None  # E3 : aucune qualification, aucune mesure
    vp = sum(1 for p, c in items if p and c)
    fp = sum(1 for p, c in items if p and c is False)
    fn = sum(1 for p, _ in items if not p)
    precision = vp / (vp + fp) if vp + fp else 0.0
    rappel = vp / (vp + fp + fn) if vp + fp + fn else 0.0
    f = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
    n = vp + fp + fn
    return {
        "precision": round(precision, 3),
        "rappel": round(rappel, 3),
        "f_score": round(f, 3),
        "nb_questions": n,
        "reserve": None if n >= seuil else f"Échantillon de {n} questions (< {seuil}) : mesures indicatives.",
    }
