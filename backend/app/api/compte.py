"""Signalements (UC-17), abonnement et paiement mobile (UC-18 à UC-20), notifications."""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import journaliser, utilisateur_courant
from app.config import PRIX_ABONNEMENT
from app.infrastructure.db import Notification, Paiement, Signalement, Utilisateur, get_db

router = APIRouter(tags=["Compte"])


# ---------- UC-17 ----------

class SignalementIn(BaseModel):
    type: str = Field(pattern="^(REPONSE_FAUSSE|INFO_MANQUANTE|PRODUIT_ABSENT|AVIS)$")
    message: str = Field(min_length=3)
    consultation_id: int | None = None
    medicament_id: int | None = None
    note: int | None = Field(None, ge=1, le=5)


@router.post("/signalements")
def signaler(data: SignalementIn, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    s = Signalement(auteur_id=u.id, prioritaire=u.role != "USAGER", **data.model_dump())  # A2 : pro = prioritaire
    db.add(s)
    db.flush()
    return {"id": s.id, "message": "Merci, votre signalement sera instruit."}


@router.get("/signalements")
def mes_signalements(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    return [{"id": s.id, "type": s.type, "message": s.message, "etat": s.etat, "suite": s.suite}
            for s in db.query(Signalement).filter_by(auteur_id=u.id).order_by(Signalement.id.desc())]


# ---------- UC-18 / UC-19 / UC-20 ----------

class PaiementIn(BaseModel):
    operateur: str = Field(pattern="^(MTN_MOMO|ORANGE_MONEY)$")
    telephone: str = Field(pattern=r"^[62]\d{8}$")
    mois: int = Field(1, ge=1, le=12)


@router.get("/abonnement")
def mon_abonnement(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    actif = bool(u.abonne_jusquau and u.abonne_jusquau >= date.today())
    paiements = db.query(Paiement).filter_by(utilisateur_id=u.id).order_by(Paiement.id.desc()).all()
    return {
        "actif": actif, "jusquau": u.abonne_jusquau, "prix_mensuel": PRIX_ABONNEMENT,
        "paiements": [{"id": p.id, "montant": p.montant, "etat": p.etat, "reference": p.reference, "date": p.cree_le} for p in paiements],
    }


@router.post("/abonnement")
def souscrire(data: PaiementIn, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    """Paiement mobile SIMULÉ (prototype) : un numéro finissant par 0000 simule un échec.

    Pour la production, remplacer ce bloc par l'appel à l'agrégateur (ex. CinetPay, Campay) et son webhook.
    """
    montant = PRIX_ABONNEMENT * data.mois
    reussi = not data.telephone.endswith("0000")
    p = Paiement(utilisateur_id=u.id, objet=f"Abonnement {data.mois} mois", montant=montant, operateur=data.operateur,
                 telephone=data.telephone, etat="REUSSI" if reussi else "ECHOUE", reference=uuid.uuid4().hex[:12].upper())
    db.add(p)
    if not reussi:  # UC-18 E1 : l'accès gratuit aux fiches et à la vérification est conservé
        raise HTTPException(402, "Le paiement a échoué. Votre accès gratuit aux fiches est conservé.")
    depart = max(u.abonne_jusquau or date.today(), date.today())
    u.abonne_jusquau = depart + timedelta(days=30 * data.mois)
    db.add(u)
    journaliser(db, u.id, "paiement", montant=montant, reference=p.reference)
    return {"recu": {"reference": p.reference, "montant": montant, "devise": "FCFA", "operateur": data.operateur,
                     "objet": p.objet, "valable_jusquau": u.abonne_jusquau}}


@router.delete("/abonnement")
def resilier(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    u.abonne_jusquau = None
    db.add(u)
    journaliser(db, u.id, "resiliation")
    return {"message": "Abonnement résilié. Vous revenez au régime gratuit."}


# ---------- Notifications ----------

@router.get("/notifications")
def notifications(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    lignes = db.query(Notification).filter_by(utilisateur_id=u.id).order_by(Notification.id.desc()).limit(50).all()
    resultat = [{"id": n.id, "message": n.message, "lue": n.lue, "date": n.cree_le} for n in lignes]
    for n in lignes:
        n.lue = True
    return resultat
