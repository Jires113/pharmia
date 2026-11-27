import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from app.config import JWT_HEURES, JWT_SECRET


def hacher(mot_de_passe: str) -> str:
    sel = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000)
    return base64.b64encode(sel).decode() + "$" + base64.b64encode(h).decode()


def verifier(mot_de_passe: str, stocke: str) -> bool:
    try:
        sel, h = (base64.b64decode(x) for x in stocke.split("$"))
    except ValueError:
        return False
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel, 200_000), h)


def creer_jeton(utilisateur_id: int, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=JWT_HEURES)
    return jwt.encode({"sub": str(utilisateur_id), "role": role, "exp": exp}, JWT_SECRET, algorithm="HS256")


def lire_jeton(jeton: str) -> int | None:
    try:
        return int(jwt.decode(jeton, JWT_SECRET, algorithms=["HS256"])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
