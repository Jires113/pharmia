import os


def _url_base() -> str:
    url = os.getenv("DATABASE_URL", "sqlite:///./pharmia.db")
    # Render fournit "postgres://..." ; SQLAlchemy + psycopg 3 attend "postgresql+psycopg://..."
    for prefixe in ("postgres://", "postgresql://"):
        if url.startswith(prefixe):
            return "postgresql+psycopg://" + url[len(prefixe):]
    return url


DATABASE_URL = _url_base()
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-a-changer")
JWT_HEURES = int(os.getenv("JWT_HEURES", "72"))

GROQ_API_KEY = os.getenv("GROQ_API_KEY") or None
MODELE_IA = os.getenv("GROQ_MODELE", "openai/gpt-oss-120b")
MODELE_VISION = os.getenv("GROQ_MODELE_VISION", "qwen/qwen3.8-27b")

QUOTA_GRATUIT = int(os.getenv("QUOTA_GRATUIT_MENSUEL", "20"))
QUORUM = int(os.getenv("QUORUM_VALIDATION", "3"))
NB_VALIDATEURS = int(os.getenv("NB_VALIDATEURS", "5"))
PRIX_ABONNEMENT = int(os.getenv("PRIX_ABONNEMENT_MENSUEL", "500"))  # FCFA

ADMIN_TELEPHONE = os.getenv("ADMIN_TELEPHONE", "690000000")
ADMIN_MOT_DE_PASSE = os.getenv("ADMIN_MOT_DE_PASSE", "admin123")
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() == "true"
