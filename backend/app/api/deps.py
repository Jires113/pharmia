"""Dépendances partagées : utilisateur courant, contrôle des rôles, journal, notifications."""

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.infrastructure.db import Journal, Notification, Utilisateur, get_db
from app.infrastructure.securite import lire_jeton

_bearer = HTTPBearer(auto_error=False)


def utilisateur_courant(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)
) -> Utilisateur:
    uid = lire_jeton(cred.credentials) if cred else None
    u = db.get(Utilisateur, uid) if uid else None
    if not u or not u.actif:
        raise HTTPException(401, "Session invalide ou expirée.")
    return u


def exiger_pro(u: Utilisateur = Depends(utilisateur_courant)) -> Utilisateur:
    if u.role not in ("PRO", "ADMIN"):
        raise HTTPException(403, "Réservé aux professionnels de santé validés.")
    return u


def exiger_admin(u: Utilisateur = Depends(utilisateur_courant)) -> Utilisateur:
    if u.role != "ADMIN":
        raise HTTPException(403, "Réservé à l'administrateur.")
    return u


def journaliser(db: Session, acteur_id: int | None, action: str, **details) -> None:
    db.add(Journal(acteur_id=acteur_id, action=action, details=details))


def notifier(db: Session, utilisateur_id: int, message: str) -> None:
    db.add(Notification(utilisateur_id=utilisateur_id, message=message))
