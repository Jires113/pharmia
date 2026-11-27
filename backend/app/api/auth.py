"""D1 — Compte et accès : UC-01 à UC-04."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import journaliser, utilisateur_courant
from app.infrastructure.db import Utilisateur, get_db
from app.infrastructure.securite import creer_jeton, hacher, verifier

router = APIRouter(prefix="/auth", tags=["Compte"])


class Inscription(BaseModel):
    telephone: str = Field(pattern=r"^(\+237)?[62]\d{8}$")
    nom: str = Field(min_length=2)
    mot_de_passe: str = Field(min_length=6)


class Connexion(BaseModel):
    telephone: str
    mot_de_passe: str


class Profil(BaseModel):
    nom: str | None = None
    langue: str | None = None
    alertes: bool | None = None


class DemandePro(BaseModel):
    profession: str = Field(pattern="^(PHARMACIEN|MEDECIN|INFIRMIER)$")
    numero_ordre: str = Field(min_length=3)


def vue(u: Utilisateur) -> dict:
    return {
        "id": u.id, "telephone": u.telephone, "nom": u.nom, "role": u.role, "langue": u.langue,
        "alertes": u.alertes, "profession": u.profession, "demande_pro": u.demande_pro,
        "abonne_jusquau": u.abonne_jusquau, "questions_mois": u.questions_mois,
    }


def _telephone(t: str) -> str:
    return t.removeprefix("+237")


@router.post("/inscription")
def inscription(data: Inscription, db: Session = Depends(get_db)):
    tel = _telephone(data.telephone)
    if db.query(Utilisateur).filter_by(telephone=tel).first():
        raise HTTPException(409, "Ce numéro a déjà un compte.")
    u = Utilisateur(telephone=tel, nom=data.nom, mot_de_passe=hacher(data.mot_de_passe))
    db.add(u)
    db.flush()
    journaliser(db, u.id, "inscription")
    return {"jeton": creer_jeton(u.id, u.role), "utilisateur": vue(u)}


@router.post("/connexion")
def connexion(data: Connexion, db: Session = Depends(get_db)):
    u = db.query(Utilisateur).filter_by(telephone=_telephone(data.telephone)).first()
    if not u or not verifier(data.mot_de_passe, u.mot_de_passe):
        raise HTTPException(401, "Numéro ou mot de passe incorrect.")
    if not u.actif:
        raise HTTPException(403, "Compte suspendu.")
    return {"jeton": creer_jeton(u.id, u.role), "utilisateur": vue(u)}


@router.get("/moi")
def moi(u: Utilisateur = Depends(utilisateur_courant)):
    return vue(u)


@router.put("/moi")
def modifier_profil(data: Profil, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    for champ, valeur in data.model_dump(exclude_none=True).items():
        setattr(u, champ, valeur)
    db.add(u)
    return vue(u)


@router.post("/demande-pro")
def demande_pro(data: DemandePro, u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    """UC-03 : le compte reste « usager » jusqu'à la décision de l'administrateur (UC-21)."""
    if u.role != "USAGER":
        raise HTTPException(400, "Votre compte a déjà un statut particulier.")
    u.profession, u.numero_ordre, u.demande_pro = data.profession, data.numero_ordre, "DEPOSEE"
    db.add(u)
    journaliser(db, u.id, "demande_pro", profession=data.profession)
    return vue(u)


@router.delete("/moi")
def demander_suppression(u: Utilisateur = Depends(utilisateur_courant), db: Session = Depends(get_db)):
    """UC-04 A3 : la demande est traitée par l'administrateur (UC-24)."""
    journaliser(db, u.id, "demande_suppression_compte")
    return {"message": "Votre demande de suppression a été transmise à l'administrateur."}
