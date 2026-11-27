"""Cas d'utilisation du domaine. Ils ne connaissent que les ports."""

from app.domaine import regles
from app.domaine.entites import Reponse, StatutReponse
from app.domaine.ports import GenerateurReponse, RechercheExtraits


class PoserQuestion:
    """UC-07 : répondre uniquement à partir des fiches validées, avec garde-fous."""

    def __init__(self, recherche: RechercheExtraits, generateur: GenerateurReponse) -> None:
        self.recherche = recherche
        self.generateur = generateur

    def executer(self, question: str, medicament_id: int | None = None, contexte: list[dict] | None = None) -> Reponse:
        if regles.hors_perimetre(question):
            return Reponse.orientation()

        extraits = self.recherche.rechercher(question, medicament_id, limite=6)
        if not extraits:
            return Reponse.sans_source()

        reponse = self.generateur.generer(question, extraits, contexte or [])

        # Garde-fou 1 : on ne garde que des sources réellement fournies.
        fournies = {e.reference for e in extraits}
        reponse.sources = [s for s in reponse.sources if s in fournies]
        if reponse.statut == StatutReponse.SOURCEE and not reponse.sources:
            return Reponse.sans_source()

        cites = [e for e in extraits if e.reference in reponse.sources]
        # Garde-fou 2 : médicament sur ordonnance = hors périmètre.
        if cites and all(e.sur_ordonnance for e in cites):
            return Reponse.orientation()
        # Garde-fou 3 : médicament déprécié annoncé d'emblée, sans posologie (E3).
        deprecies = sorted({e.medicament for e in cites if e.deprecie})
        if deprecies:
            return Reponse(
                f"ATTENTION : {', '.join(deprecies)} est déprécié (retiré, falsifié ou périmé). "
                "Ne le consommez pas et rapprochez-vous d'une pharmacie.",
                sources=reponse.sources,
                statut=StatutReponse.DEPRECIE,
            )
        return reponse
