"""Recherche d'extraits par mots-clés dans les fiches publiées (implémente RechercheExtraits).

Volontairement simple ; remplaçable par une recherche vectorielle (pgvector) sans toucher au domaine.
"""

import re

from sqlalchemy.orm import Session

from app.domaine.entites import RUBRIQUES, Extrait
from app.domaine.regles import normaliser
from app.infrastructure.db import Medicament

_MOTS_VIDES = set("le la les un une des de du et ou a au aux en est je j ai il on que qui quoi pour par sur avec "
                  "dans ce ces mon ma mes peut puis combien comment quel quelle quels quand prendre".split())
# Mots courants → rubrique de fiche concernée.
_INDICES = {
    "posologie": ["dose", "combien", "fois", "comprime", "prendre", "posologie", "jour", "heure"],
    "effets_secondaires": ["effet", "secondaire", "danger", "risque"],
    "contre_indications": ["contre", "interdit", "eviter", "allergie", "pas prendre"],
    "interactions": ["melanger", "associer", "ensemble", "interaction", "alcool"],
    "usages": ["sert", "soigne", "traite", "usage", "pourquoi", "contre quoi"],
}


def _mots(texte: str) -> set[str]:
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in _MOTS_VIDES and len(m) > 2}


class RechercheMotsCles:
    def __init__(self, db: Session) -> None:
        self.db = db

    def rechercher(self, question: str, medicament_id: int | None, limite: int) -> list[Extrait]:
        q = normaliser(question)
        mots = _mots(question)
        requete = self.db.query(Medicament)
        if medicament_id:
            medicaments = requete.filter(Medicament.id == medicament_id).all()
        else:
            # Le(s) médicament(s) doivent être nommés dans la question (UC-07 A1 : plusieurs possibles).
            medicaments = [m for m in requete.all() if mots & (_mots(m.nom_commercial) | _mots(m.dci))]
        extraits = []
        for m in medicaments:
            for rubrique in RUBRIQUES:
                texte = (m.rubriques or {}).get(rubrique)
                if not texte:
                    continue
                score = len(mots & _mots(texte)) + 3 * sum(1 for i in _INDICES.get(rubrique, []) if i in q)
                extraits.append(Extrait(
                    medicament_id=m.id,
                    medicament=m.nom_commercial,
                    rubrique=rubrique,
                    texte=f"{m.nom_commercial} ({m.dci} {m.dosage}) — {rubrique.replace('_', ' ')} : {texte}",
                    sur_ordonnance=m.sur_ordonnance,
                    deprecie=m.etat == "DEPRECIEE",
                    score=score + 0.1,
                ))
        extraits.sort(key=lambda e: e.score, reverse=True)
        return extraits[:limite]
