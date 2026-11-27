"""D6 — Administration : UC-21 à UC-24."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import exiger_admin, journaliser, notifier
from app.api.auth import vue
from app.infrastructure.db import (
    Consultation, Journal, Medicament, Paiement, Proposition, Signalement, Utilisateur, get_db,
)

router = APIRouter(prefix="/admin", tags=["Administration"])


# ---------- UC-21 ----------

@router.get("/demandes-pro")
def demandes(a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    return [vue(u) | {"numero_ordre": u.numero_ordre} for u in db.query(Utilisateur).filter_by(demande_pro="DEPOSEE")]


class Decision(BaseModel):
    accepter: bool
    motif: str | None = None


@router.post("/demandes-pro/{utilisateur_id}")
def decider(utilisateur_id: int, data: Decision, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    u = db.get(Utilisateur, utilisateur_id)
    if not u or u.demande_pro != "DEPOSEE":
        raise HTTPException(404, "Demande introuvable.")
    u.demande_pro = "ACCEPTEE" if data.accepter else "REJETEE"
    if data.accepter:
        u.role = "PRO"
    notifier(db, u.id, "Votre statut de professionnel de santé est validé. Reconnectez-vous." if data.accepter
             else f"Votre demande de statut professionnel est rejetée. {data.motif or ''}")
    journaliser(db, a.id, "decision_pro", utilisateur=u.id, accepte=data.accepter, motif=data.motif)
    return vue(u)


# ---------- UC-22 ----------

@router.get("/tableau-de-bord")
def tableau_de_bord(a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    def compter(modele, *filtres):
        return db.query(func.count()).select_from(modele).filter(*filtres).scalar()

    questions = compter(Consultation, Consultation.type == "QUESTION")
    sans_source = compter(Consultation, Consultation.type == "QUESTION", Consultation.statut == "SANS_SOURCE")
    notes = db.query(func.avg(Signalement.note)).filter(Signalement.note.isnot(None)).scalar()
    return {
        "usagers": compter(Utilisateur, Utilisateur.role == "USAGER"),
        "professionnels": compter(Utilisateur, Utilisateur.role == "PRO"),
        "demandes_pro_en_attente": compter(Utilisateur, Utilisateur.demande_pro == "DEPOSEE"),
        "medicaments_publies": compter(Medicament, Medicament.etat == "PUBLIEE"),
        "medicaments_deprecies": compter(Medicament, Medicament.etat == "DEPRECIEE"),
        "propositions_en_validation": compter(Proposition, Proposition.etat == "EN_VALIDATION"),
        "questions_posees": questions,
        "taux_sans_source": round(sans_source / questions, 3) if questions else None,
        "verifications": compter(Consultation, Consultation.type == "VERIFICATION"),
        "signalements_ouverts": compter(Signalement, Signalement.etat != "TRAITE"),
        "note_moyenne": round(float(notes), 2) if notes else None,
        "paiements_reussis": compter(Paiement, Paiement.etat == "REUSSI"),
        "chiffre_affaires": db.query(func.coalesce(func.sum(Paiement.montant), 0)).filter(Paiement.etat == "REUSSI").scalar(),
    }


@router.get("/utilisateurs")
def utilisateurs(role: str | None = None, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    requete = db.query(Utilisateur)
    if role:
        requete = requete.filter_by(role=role)
    return [vue(u) | {"actif": u.actif} for u in requete.order_by(Utilisateur.id)]


# ---------- UC-23 ----------

class Habilitation(BaseModel):
    role: str | None = Field(None, pattern="^(USAGER|PRO|ADMIN)$")
    actif: bool | None = None


@router.put("/utilisateurs/{utilisateur_id}")
def habiliter(utilisateur_id: int, data: Habilitation, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    u = db.get(Utilisateur, utilisateur_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    if data.role:
        u.role = data.role
    if data.actif is not None:
        u.actif = data.actif
    journaliser(db, a.id, "habilitation", utilisateur=u.id, **data.model_dump(exclude_none=True))
    return vue(u) | {"actif": u.actif}


@router.get("/signalements")
def signalements(a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    return [{"id": s.id, "type": s.type, "message": s.message, "note": s.note, "etat": s.etat,
             "prioritaire": s.prioritaire, "medicament_id": s.medicament_id, "date": s.cree_le}
            for s in db.query(Signalement).order_by(Signalement.id.desc())]


class Moderation(BaseModel):
    etat: str = Field(pattern="^(EN_COURS|TRAITE|REJETE)$")
    suite: str | None = None


@router.put("/signalements/{signalement_id}")
def moderer(signalement_id: int, data: Moderation, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    s = db.get(Signalement, signalement_id)
    if not s:
        raise HTTPException(404, "Signalement introuvable.")
    s.etat, s.suite = data.etat, data.suite
    notifier(db, s.auteur_id, f"Votre signalement est {data.etat.lower()}. {data.suite or ''}")
    journaliser(db, a.id, "moderation", signalement=s.id, etat=data.etat)
    return {"ok": True}


# ---------- UC-24 ----------

@router.get("/journal")
def journal(limite: int = 200, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    return [{"date": j.cree_le, "acteur_id": j.acteur_id, "action": j.action, "details": j.details}
            for j in db.query(Journal).order_by(Journal.id.desc()).limit(limite)]


@router.get("/export-catalogue")
def export_catalogue(a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    """Sauvegarde du catalogue au format JSON (à compléter par la sauvegarde quotidienne de Render Postgres)."""
    journaliser(db, a.id, "export_catalogue")
    return [{c.name: getattr(m, c.name) for c in Medicament.__table__.columns} for m in db.query(Medicament)]


@router.delete("/utilisateurs/{utilisateur_id}")
def supprimer_donnees(utilisateur_id: int, a: Utilisateur = Depends(exiger_admin), db: Session = Depends(get_db)):
    """Droit à l'effacement : le compte est anonymisé, l'historique reste compté de façon anonyme."""
    u = db.get(Utilisateur, utilisateur_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    u.nom, u.telephone, u.actif, u.numero_ordre = "Compte supprimé", f"supprime-{u.id}", False, None
    db.query(Consultation).filter_by(utilisateur_id=u.id).update({"question": None, "reponse": None, "masquee": True})
    journaliser(db, a.id, "suppression_donnees", utilisateur=u.id)
    return {"ok": True}
