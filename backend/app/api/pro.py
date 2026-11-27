"""D3 — Catalogue (UC-10 à UC-13) et D4 — Qualité et évaluation (UC-14 à UC-16)."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import exiger_pro, journaliser, notifier
from app.api.usager import vue_medicament
from app.config import NB_VALIDATEURS, QUORUM
from app.domaine import regles
from app.domaine.entites import RUBRIQUES, SensAvis
from app.domaine.services import PoserQuestion
from app.infrastructure import ia
from app.infrastructure.db import (
    Avis, Consultation, Evaluation, LotRetire, Medicament, Proposition, QuestionBenchmark, Signalement,
    Utilisateur, get_db, maintenant,
)
from app.infrastructure.recherche import RechercheMotsCles

router = APIRouter(prefix="/pro", tags=["Professionnel"])


# ---------------- Catalogue ----------------

class FicheIn(BaseModel):
    nom_commercial: str
    dci: str
    dosage: str
    forme: str
    sur_ordonnance: bool = False
    code_barres: str | None = None
    rubriques: dict[str, str] = Field(description=f"Clés : {', '.join(RUBRIQUES)}")
    medicament_id: int | None = Field(None, description="Renseigné pour corriger une fiche existante (UC-13)")
    signalement_id: int | None = None


def vue_proposition(p: Proposition, db: Session) -> dict:
    avis = db.query(Avis).filter_by(proposition_id=p.id).all()
    return {
        "id": p.id, "medicament_id": p.medicament_id, "auteur_id": p.auteur_id, "etat": p.etat,
        "contenu": p.contenu, "avis_ia": p.avis_ia, "cree_le": p.cree_le,
        "avis": [{"validateur_id": a.validateur_id, "sens": a.sens, "motif": a.motif} for a in avis],
        "favorables": sum(1 for a in avis if a.sens == "FAVORABLE"), "quorum": QUORUM,
    }


@router.post("/propositions")
def soumettre(data: FicheIn, u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """UC-10 (ajout) ou UC-13 (correction) : contrôle IA puis envoi aux pairs."""
    if data.medicament_id is None:
        doublon = db.query(Medicament).filter(Medicament.dci.ilike(data.dci), Medicament.dosage.ilike(data.dosage),
                                              Medicament.nom_commercial.ilike(data.nom_commercial)).first()
        if doublon:  # UC-10 E1
            raise HTTPException(409, f"Déjà au catalogue (id {doublon.id}) : proposez une correction.")
    elif not db.get(Medicament, data.medicament_id):
        raise HTTPException(404, "Médicament à corriger introuvable.")

    contenu = data.model_dump(exclude={"medicament_id", "signalement_id"})
    p = Proposition(medicament_id=data.medicament_id, auteur_id=u.id, contenu=contenu,
                    avis_ia=ia.juge().examiner(contenu))
    db.add(p)
    db.flush()

    # Sollicite jusqu'à NB_VALIDATEURS autres professionnels.
    pairs = db.query(Utilisateur).filter(Utilisateur.role == "PRO", Utilisateur.id != u.id,
                                         Utilisateur.actif.is_(True)).limit(NB_VALIDATEURS).all()
    for pair in pairs:
        notifier(db, pair.id, f"Nouvelle fiche à valider : {data.nom_commercial} (proposition {p.id}).")
    if data.signalement_id and (s := db.get(Signalement, data.signalement_id)):  # UC-13 A2
        s.etat, s.suite = "EN_COURS", f"Correction proposée (proposition {p.id})."
        notifier(db, s.auteur_id, f"Votre signalement a donné lieu à une correction de la fiche {data.nom_commercial}.")
    journaliser(db, u.id, "proposition_soumise", proposition=p.id)
    return vue_proposition(p, db)


@router.get("/propositions")
def a_valider(u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """UC-11 A2 : liste des fiches en attente que je n'ai ni rédigées ni encore évaluées."""
    deja = {a.proposition_id for a in db.query(Avis).filter_by(validateur_id=u.id)}
    props = db.query(Proposition).filter(Proposition.etat == "EN_VALIDATION", Proposition.auteur_id != u.id).all()
    return [vue_proposition(p, db) for p in props if p.id not in deja]


@router.get("/mes-propositions")
def mes_propositions(u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    return [vue_proposition(p, db) for p in db.query(Proposition).filter_by(auteur_id=u.id).order_by(Proposition.id.desc())]


class AvisIn(BaseModel):
    sens: SensAvis
    motif: str = Field(min_length=3)


@router.post("/propositions/{proposition_id}/avis")
def donner_avis(proposition_id: int, data: AvisIn, u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    p = db.get(Proposition, proposition_id)
    if not p or p.etat != "EN_VALIDATION":
        raise HTTPException(404, "Proposition introuvable ou déjà traitée.")
    if p.auteur_id == u.id:
        raise HTTPException(403, "L'auteur ne peut pas valider sa propre fiche.")
    if db.query(Avis).filter_by(proposition_id=p.id, validateur_id=u.id).first():
        raise HTTPException(409, "Vous avez déjà donné votre avis.")
    db.add(Avis(proposition_id=p.id, validateur_id=u.id, sens=data.sens.value, motif=data.motif))
    db.flush()

    avis = [SensAvis(a.sens) for a in db.query(Avis).filter_by(proposition_id=p.id)]
    decision = regles.statuer_proposition(avis, QUORUM, NB_VALIDATEURS)
    nom = p.contenu["nom_commercial"]
    if decision == "PUBLIER":
        _publier(p, db)
        notifier(db, p.auteur_id, f"Votre fiche {nom} est publiée.")
    elif decision == "REJETER":
        p.etat = "REJETEE"
        notifier(db, p.auteur_id, f"Votre fiche {nom} a été rejetée. Consultez les motifs des validateurs.")
    elif data.sens == SensAvis.AMENDEMENT:
        notifier(db, p.auteur_id, f"Un amendement est demandé sur {nom} : {data.motif}")
    journaliser(db, u.id, "avis", proposition=p.id, sens=data.sens.value, decision=decision)
    return {"decision": decision, "proposition": vue_proposition(p, db)}


def _publier(p: Proposition, db: Session) -> None:
    c = p.contenu
    champs = dict(nom_commercial=c["nom_commercial"], dci=c["dci"], dosage=c["dosage"], forme=c["forme"],
                  sur_ordonnance=c["sur_ordonnance"], code_barres=c.get("code_barres"), rubriques=c["rubriques"])
    if p.medicament_id:  # correction : nouvelle version, l'ancienne n'alimente plus les réponses
        m = db.get(Medicament, p.medicament_id)
        for k, v in champs.items():
            setattr(m, k, v)
        m.version += 1
        m.maj_le = maintenant()
        # Le benchmark fondé sur l'ancienne version devient périmé.
        db.query(QuestionBenchmark).filter_by(medicament_id=m.id).update({"perimee": True})
    else:
        m = Medicament(**champs)
        db.add(m)
        db.flush()
        p.medicament_id = m.id
    p.etat = "PUBLIEE"


class DepreciationIn(BaseModel):
    motif: str = Field(pattern="^(LOT_PERIME|RETRAIT_MARCHE|PRODUIT_FALSIFIE|POSOLOGIE_REEVALUEE)$")
    lots: list[str] = Field(default=[], description="Vide = toute la fiche ; sinon seuls ces lots sont visés")
    reference_officielle: str | None = None
    commentaire: str | None = None


@router.post("/medicaments/{medicament_id}/deprecier")
def deprecier(medicament_id: int, data: DepreciationIn, u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """UC-12 : avec des lots, seuls ces lots sont retirés ; sans lot, la fiche entière est dépréciée."""
    m = db.get(Medicament, medicament_id)
    if not m:
        raise HTTPException(404, "Médicament introuvable.")
    if data.lots:
        for numero in data.lots:
            db.add(LotRetire(medicament_id=m.id, numero=numero.strip(), reference=data.reference_officielle))
        message = f"Alerte : lot(s) {', '.join(data.lots)} de {m.nom_commercial} retiré(s). Ne les consommez pas."
    else:
        m.etat = "DEPRECIEE"
        m.motif_depreciation = f"{data.motif} — {data.commentaire or ''} {data.reference_officielle or ''}".strip(" —")
        m.maj_le = maintenant()
        db.query(QuestionBenchmark).filter_by(medicament_id=m.id).update({"perimee": True})
        message = f"Alerte : {m.nom_commercial} est déprécié ({data.motif}). Ne le consommez pas."
    # Alerte aux usagers qui ont consulté ce médicament (s'ils ont activé les alertes).
    concernes = {c.utilisateur_id for c in db.query(Consultation).filter_by(medicament_id=m.id)}
    for uid in concernes:
        cible = db.get(Utilisateur, uid)
        if cible and cible.alertes:
            notifier(db, uid, message)
    journaliser(db, u.id, "depreciation", medicament=m.id, motif=data.motif, lots=data.lots)
    return {"medicament": vue_medicament(m), "usagers_alertes": len(concernes)}


# ---------------- Évaluation ----------------

class QuestionEval(BaseModel):
    question: str
    reponse_attendue: str | None = None


class EvaluationIn(BaseModel):
    source: str = Field("PROPRES", pattern="^(PROPRES|BENCHMARK)$")
    questions: list[QuestionEval] = []  # UC-14 ; complète le benchmark si source=BENCHMARK (UC-15 A2)
    nb_benchmark: int = 20
    verser_benchmark: bool = True  # UC-14 A3


@router.post("/evaluations")
def lancer_evaluation(data: EvaluationIn, u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """Soumet chaque question au moteur et remplit les réponses (UC-14 étape 5 / UC-15)."""
    questions = [q.model_dump() for q in data.questions]
    if data.source == "BENCHMARK":
        jeu = db.query(QuestionBenchmark).filter_by(perimee=False).limit(data.nb_benchmark).all()
        questions = [{"question": b.question, "reponse_attendue": b.reponse_attendue} for b in jeu] + questions
    if not questions:
        raise HTTPException(400, "Aucune question à évaluer.")

    service = PoserQuestion(RechercheMotsCles(db), ia.generateur())
    items = []
    for q in questions:
        try:
            r = service.executer(q["question"])
            items.append({**q, "reponse": r.texte, "statut": r.statut.value, "presentable": r.est_presentable(), "correcte": None})
        except ia.IAIndisponible:  # E2 : la question reste en attente, sans perte
            items.append({**q, "reponse": None, "statut": "EN_ATTENTE", "presentable": False, "correcte": None})
    e = Evaluation(evaluateur_id=u.id, source=data.source, items=items, verser_benchmark=data.verser_benchmark)
    db.add(e)
    db.flush()
    return {"id": e.id, "items": items}


class Qualification(BaseModel):
    correctes: list[bool | None]  # une valeur par question, dans l'ordre


@router.put("/evaluations/{evaluation_id}")
def qualifier(evaluation_id: int, data: Qualification, u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """UC-14 étapes 6-9 : qualification, calcul des mesures, versement au benchmark."""
    e = db.get(Evaluation, evaluation_id)
    if not e or e.evaluateur_id != u.id:
        raise HTTPException(404, "Évaluation introuvable.")
    if len(data.correctes) != len(e.items):
        raise HTTPException(400, f"{len(e.items)} qualifications attendues.")
    items = [{**it, "correcte": c} for it, c in zip(e.items, data.correctes)]
    e.items = items
    e.resultats = regles.mesures([(it["presentable"], it["correcte"]) for it in items if it["statut"] != "EN_ATTENTE"])
    if e.resultats is None:
        raise HTTPException(400, "Aucune réponse qualifiée : aucune mesure ne peut être calculée.")
    if e.verser_benchmark and e.source == "PROPRES":
        for it in items:
            if it["correcte"] is not None and it.get("reponse_attendue"):
                db.add(QuestionBenchmark(question=it["question"], reponse_attendue=it["reponse_attendue"]))
    journaliser(db, u.id, "evaluation", evaluation=e.id, **e.resultats)
    return {"id": e.id, "resultats": e.resultats, "items": items}


@router.get("/evaluations")
def resultats(u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """UC-16 : mes évaluations et leur évolution dans le temps (toutes pour l'administrateur)."""
    requete = db.query(Evaluation)
    if u.role != "ADMIN":
        requete = requete.filter_by(evaluateur_id=u.id)
    return [{"id": e.id, "date": e.cree_le, "source": e.source, "resultats": e.resultats, "nb_questions": len(e.items)}
            for e in requete.order_by(Evaluation.cree_le)]


@router.get("/benchmark")
def benchmark(u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    return [{"id": b.id, "question": b.question, "reponse_attendue": b.reponse_attendue, "perimee": b.perimee}
            for b in db.query(QuestionBenchmark).all()]


@router.get("/signalements")
def signalements_a_traiter(u: Utilisateur = Depends(exiger_pro), db: Session = Depends(get_db)):
    """Les signalements sur le contenu, prioritaires d'abord, pour corriger (UC-13) ou déprécier (UC-12)."""
    lignes = db.query(Signalement).filter(Signalement.etat != "TRAITE").order_by(Signalement.prioritaire.desc(), Signalement.id)
    return [{"id": s.id, "type": s.type, "medicament_id": s.medicament_id, "message": s.message,
             "prioritaire": s.prioritaire, "etat": s.etat} for s in lignes]
