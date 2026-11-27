"""D2 — Consultation et assistance : UC-05 à UC-09."""

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import utilisateur_courant
from app.config import QUOTA_GRATUIT
from app.domaine import regles
from app.domaine.services import PoserQuestion
from app.infrastructure import ia
from app.infrastructure.db import Consultation, LotRetire, Medicament, Utilisateur, get_db
from app.infrastructure.recherche import RechercheMotsCles

router = APIRouter(tags=["Usager"])


def vue_medicament(m: Medicament) -> dict:
    return {
        "id": m.id, "nom_commercial": m.nom_commercial, "dci": m.dci, "dosage": m.dosage, "forme": m.forme,
        "sur_ordonnance": m.sur_ordonnance, "code_barres": m.code_barres, "etat": m.etat,
        "motif_depreciation": m.motif_depreciation, "version": m.version, "maj_le": m.maj_le,
        "rubriques": m.rubriques,
    }


def _tracer(db: Session, u: Utilisateur, type_: str, m: Medicament | None = None, **champs) -> Consultation:
    c = Consultation(utilisateur_id=u.id, type=type_, medicament_id=m.id if m else None,
                     version_vue=m.version if m else None, **champs)
    db.add(c)
    db.flush()
    return c


# ---------- UC-05 : rechercher ----------

@router.get("/medicaments")
def rechercher(q: str = "", db: Session = Depends(get_db)):
    requete = db.query(Medicament)
    if q.strip():
        motif = f"%{q.strip()}%"
        requete = requete.filter(or_(Medicament.nom_commercial.ilike(motif), Medicament.dci.ilike(motif)))
    return [vue_medicament(m) for m in requete.order_by(Medicament.nom_commercial).limit(50)]


@router.get("/medicaments/{medicament_id}")
def fiche(medicament_id: int, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    m = db.get(Medicament, medicament_id)
    if not m:
        raise HTTPException(404, "Médicament introuvable.")
    _tracer(db, u, "RECHERCHE", m)
    return vue_medicament(m)


# ---------- UC-06 : identifier par scan ----------

@router.get("/scan/code/{code}")
def scan_code_barres(code: str, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    m = db.query(Medicament).filter_by(code_barres=code).first()
    if not m:
        raise HTTPException(404, "Produit non reconnu. Essayez la recherche par nom.")
    _tracer(db, u, "SCAN", m)
    return vue_medicament(m)


@router.post("/scan/photo")
async def scan_photo(image: UploadFile = File(...), u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(400, "Image JPEG, PNG ou WebP attendue.")
    try:
        lu = ia.lecteur().lire(await image.read(), image.content_type)
    except ia.IAIndisponible as e:
        raise HTTPException(503, str(e))
    m = None
    if lu.get("code_barres"):
        m = db.query(Medicament).filter_by(code_barres=lu["code_barres"]).first()
    if not m and lu.get("nom"):
        mots = regles.normaliser(lu["nom"])
        m = next((x for x in db.query(Medicament).all()
                  if regles.normaliser(x.nom_commercial) in mots or regles.normaliser(x.dci) in mots), None)
    _tracer(db, u, "SCAN", m)
    return {"lu": lu, "medicament": vue_medicament(m) if m else None}


# ---------- UC-07 : interroger l'assistant ----------

class QuestionIn(BaseModel):
    question: str
    medicament_id: int | None = None
    contexte: list[dict] = []  # A3 : échanges précédents [{question, reponse}]


@router.post("/questions")
def poser_question(data: QuestionIn, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    mois = date.today().strftime("%Y-%m")
    if u.mois_quota != mois:
        u.mois_quota, u.questions_mois = mois, 0
    abonne = bool(u.abonne_jusquau and u.abonne_jusquau >= date.today())
    if not regles.peut_interroger(u.questions_mois, QUOTA_GRATUIT, abonne, u.role != "USAGER"):
        raise HTTPException(402, "Quota mensuel épuisé. Les fiches et la vérification restent gratuites ; "
                                 "un abonnement lève la limite.")

    service = PoserQuestion(RechercheMotsCles(db), ia.generateur())
    try:
        reponse = service.executer(data.question, data.medicament_id, data.contexte)
    except ia.IAIndisponible as e:
        raise HTTPException(503, str(e))

    if reponse.est_presentable():
        u.questions_mois += 1
    db.add(u)
    m = db.get(Medicament, data.medicament_id) if data.medicament_id else None
    c = _tracer(db, u, "QUESTION", m, question=data.question, reponse=reponse.texte,
                statut=reponse.statut.value, sources=reponse.sources)
    return {
        "consultation_id": c.id,
        "reponse": reponse.texte,
        "statut": reponse.statut.value,
        "sources": [{"id": s, "medicament_id": int(s.split(":")[0]), "rubrique": s.split(":")[1]} for s in reponse.sources],
        "avertissement": reponse.avertissement,
        "questions_restantes": None if abonne or u.role != "USAGER" else max(0, QUOTA_GRATUIT - u.questions_mois),
    }


# ---------- UC-08 : vérifier la conformité ----------

class VerificationIn(BaseModel):
    medicament_id: int | None = None
    numero_lot: str | None = None
    date_peremption: date | None = None
    dosage_lu: str | None = None


@router.post("/verifications")
def verifier(data: VerificationIn, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    m = db.get(Medicament, data.medicament_id) if data.medicament_id else None
    lot_retire = None
    if m and data.numero_lot:
        lot_retire = db.query(LotRetire).filter(LotRetire.medicament_id == m.id,
                                                LotRetire.numero.ilike(data.numero_lot.strip())).first()
    verdict, controles = regles.verifier_conformite(
        connu=m is not None,
        deprecie=bool(m and m.etat == "DEPRECIEE"),
        lot_retire=lot_retire is not None,
        date_peremption=data.date_peremption,
        dosage_lu=data.dosage_lu,
        dosage_fiche=m.dosage if m else None,
        aujourdhui=date.today(),
    )
    _tracer(db, u, "VERIFICATION", m, statut=verdict.value, reponse=regles.CONDUITE[verdict])
    return {
        "verdict": verdict.value,
        "controles": [c.__dict__ for c in controles],
        "conduite": regles.CONDUITE[verdict],
        "reference_retrait": lot_retire.reference if lot_retire else None,
        "portee": "Vérification documentaire (catalogue et décisions connues), pas une analyse du produit.",
    }


# ---------- UC-09 : historique ----------

@router.get("/historique")
def historique(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    lignes = (db.query(Consultation).filter_by(utilisateur_id=u.id, masquee=False)
              .order_by(Consultation.cree_le.desc()).limit(100).all())
    resultat = []
    for c in lignes:
        m = db.get(Medicament, c.medicament_id) if c.medicament_id else None
        resultat.append({
            "id": c.id, "type": c.type, "date": c.cree_le, "question": c.question, "reponse": c.reponse,
            "statut": c.statut, "medicament": {"id": m.id, "nom": m.nom_commercial} if m else None,
            # E2 / étape 4 : la fiche a changé ou a été dépréciée depuis la consultation.
            "alerte": ("Médicament déprécié depuis" if m and m.etat == "DEPRECIEE"
                       else "Fiche mise à jour depuis" if m and c.version_vue and m.version > c.version_vue else None),
        })
    return resultat


@router.delete("/historique/{consultation_id}")
def masquer(consultation_id: int, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    """A2 : l'entrée disparaît de l'affichage mais reste comptée dans les statistiques."""
    c = db.get(Consultation, consultation_id)
    if not c or c.utilisateur_id != u.id:
        raise HTTPException(404, "Entrée introuvable.")
    c.masquee = True
    return {"ok": True}
