"""Le domaine se teste sans base ni réseau, grâce aux ports."""

from datetime import date

from app.domaine import regles
from app.domaine.entites import Extrait, Reponse, SensAvis, StatutReponse, Verdict
from app.domaine.services import PoserQuestion


class RechercheFigee:
    def __init__(self, extraits):
        self.extraits = extraits

    def rechercher(self, question, medicament_id, limite):
        return self.extraits


class GenerateurFige:
    def __init__(self, reponse):
        self.reponse = reponse

    def generer(self, question, extraits, contexte):
        return self.reponse


EXTRAIT = Extrait(1, "Doliprane", "posologie", "1 à 2 comprimés")


def test_sans_extrait_le_systeme_dit_ne_pas_savoir():
    r = PoserQuestion(RechercheFigee([]), GenerateurFige(None)).executer("posologie du Doliprane ?")
    assert r.statut == StatutReponse.SANS_SOURCE and not r.est_presentable()


def test_une_source_inventee_est_ecartee():
    r = PoserQuestion(RechercheFigee([EXTRAIT]), GenerateurFige(Reponse("2 cp", sources=["99:posologie"]))).executer("dose ?")
    assert r.statut == StatutReponse.SANS_SOURCE


def test_question_de_diagnostic_orientee():
    r = PoserQuestion(RechercheFigee([EXTRAIT]), GenerateurFige(None)).executer("Je suis enceinte, puis-je en prendre ?")
    assert r.statut == StatutReponse.ORIENTATION


def test_medicament_deprecie_sans_posologie():
    e = Extrait(1, "Doliprane", "posologie", "1 à 2 comprimés", deprecie=True)
    r = PoserQuestion(RechercheFigee([e]), GenerateurFige(Reponse("1 à 2 comprimés", sources=[e.reference]))).executer("dose ?")
    assert r.statut == StatutReponse.DEPRECIE and "comprimés" not in r.texte


def test_medicament_sur_ordonnance_hors_perimetre():
    e = Extrait(2, "Amoxicilline", "posologie", "selon prescription", sur_ordonnance=True)
    r = PoserQuestion(RechercheFigee([e]), GenerateurFige(Reponse("x", sources=[e.reference]))).executer("dose ?")
    assert r.statut == StatutReponse.ORIENTATION


def test_quorum():
    F, D = SensAvis.FAVORABLE, SensAvis.DEFAVORABLE
    assert regles.statuer_proposition([F, F, F], 3, 5) == "PUBLIER"
    assert regles.statuer_proposition([F, D], 3, 5) == "ATTENDRE"
    assert regles.statuer_proposition([D, D, D], 3, 5) == "REJETER"


def test_conformite():
    jour = date(2026, 6, 1)
    v, _ = regles.verifier_conformite(True, False, False, date(2026, 1, 1), None, None, jour)
    assert v == Verdict.DEPRECIE  # périmé
    v, _ = regles.verifier_conformite(False, False, False, None, None, None, jour)
    assert v == Verdict.DOUTEUX  # inconnu
    v, _ = regles.verifier_conformite(True, False, False, None, "1000 mg", "500 mg", jour)
    assert v == Verdict.INDETERMINE  # contradiction
    v, _ = regles.verifier_conformite(True, False, True, date(2027, 1, 1), None, None, jour)
    assert v == Verdict.DEPRECIE  # lot retiré
    v, _ = regles.verifier_conformite(True, False, False, date(2027, 1, 1), "500mg", "500 mg", jour)
    assert v == Verdict.CONFORME


def test_mesures():
    # 2 correctes, 1 fausse, 1 sans source (= non trouvée)
    m = regles.mesures([(True, True), (True, True), (True, False), (False, None)])
    assert m["precision"] == 0.667 and m["rappel"] == 0.5 and m["reserve"]
    assert regles.mesures([(True, None)]) is None
