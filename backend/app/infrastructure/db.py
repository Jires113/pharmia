"""Persistance : moteur SQLAlchemy et tables. SQLite en local, PostgreSQL sur Render."""

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.config import DATABASE_URL

_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
moteur = create_engine(DATABASE_URL, connect_args=_args, pool_pre_ping=True)
SessionLocale = sessionmaker(bind=moteur, autoflush=False, expire_on_commit=False)


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Utilisateur(Base):
    __tablename__ = "utilisateurs"
    id: Mapped[int] = mapped_column(primary_key=True)
    telephone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    nom: Mapped[str] = mapped_column(String(120))
    mot_de_passe: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="USAGER")
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    langue: Mapped[str] = mapped_column(String(5), default="fr")
    alertes: Mapped[bool] = mapped_column(Boolean, default=True)
    # Demande de statut professionnel (UC-03 / UC-21)
    profession: Mapped[str | None] = mapped_column(String(30), nullable=True)
    numero_ordre: Mapped[str | None] = mapped_column(String(60), nullable=True)
    demande_pro: Mapped[str | None] = mapped_column(String(20), nullable=True)  # DEPOSEE / ACCEPTEE / REJETEE
    # Quota et abonnement (UC-07 E4 / UC-18..20)
    mois_quota: Mapped[str] = mapped_column(String(7), default="")
    questions_mois: Mapped[int] = mapped_column(Integer, default=0)
    abonne_jusquau: Mapped[date | None] = mapped_column(Date, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Medicament(Base):
    """Fiche publiée (seule source des réponses). Créée uniquement par validation d'une proposition."""

    __tablename__ = "medicaments"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom_commercial: Mapped[str] = mapped_column(String(120), index=True)
    dci: Mapped[str] = mapped_column(String(120), index=True)
    dosage: Mapped[str] = mapped_column(String(40))
    forme: Mapped[str] = mapped_column(String(40))
    sur_ordonnance: Mapped[bool] = mapped_column(Boolean, default=False)
    code_barres: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    rubriques: Mapped[dict] = mapped_column(JSON, default=dict)
    etat: Mapped[str] = mapped_column(String(20), default="PUBLIEE")
    version: Mapped[int] = mapped_column(Integer, default=1)
    motif_depreciation: Mapped[str | None] = mapped_column(Text, nullable=True)
    maj_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Proposition(Base):
    """Ajout (UC-10) ou correction (UC-13) d'une fiche, soumis au juge IA puis aux pairs (UC-11)."""

    __tablename__ = "propositions"
    id: Mapped[int] = mapped_column(primary_key=True)
    medicament_id: Mapped[int | None] = mapped_column(ForeignKey("medicaments.id"), nullable=True)
    auteur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"))
    contenu: Mapped[dict] = mapped_column(JSON)
    etat: Mapped[str] = mapped_column(String(20), default="EN_VALIDATION")
    avis_ia: Mapped[list] = mapped_column(JSON, default=list)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Avis(Base):
    __tablename__ = "avis"
    id: Mapped[int] = mapped_column(primary_key=True)
    proposition_id: Mapped[int] = mapped_column(ForeignKey("propositions.id"), index=True)
    validateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"))
    sens: Mapped[str] = mapped_column(String(20))
    motif: Mapped[str] = mapped_column(Text)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class LotRetire(Base):
    """Lots visés par une dépréciation ou une décision de retrait (UC-12, référentiel)."""

    __tablename__ = "lots_retires"
    id: Mapped[int] = mapped_column(primary_key=True)
    medicament_id: Mapped[int] = mapped_column(ForeignKey("medicaments.id"), index=True)
    numero: Mapped[str] = mapped_column(String(60))
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)


class Consultation(Base):
    """Historique (UC-09) et journal des questions pour le suivi de qualité."""

    __tablename__ = "consultations"
    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"), index=True)
    type: Mapped[str] = mapped_column(String(20))  # RECHERCHE / SCAN / QUESTION / VERIFICATION
    medicament_id: Mapped[int | None] = mapped_column(ForeignKey("medicaments.id"), nullable=True)
    version_vue: Mapped[int | None] = mapped_column(Integer, nullable=True)
    question: Mapped[str | None] = mapped_column(Text, nullable=True)
    reponse: Mapped[str | None] = mapped_column(Text, nullable=True)
    statut: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    masquee: Mapped[bool] = mapped_column(Boolean, default=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Evaluation(Base):
    """Campagne d'évaluation (UC-14/15) : items = [{question, attendue, reponse, presentable, correcte}]."""

    __tablename__ = "evaluations"
    id: Mapped[int] = mapped_column(primary_key=True)
    evaluateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"))
    source: Mapped[str] = mapped_column(String(20))  # PROPRES / BENCHMARK
    items: Mapped[list] = mapped_column(JSON, default=list)
    verser_benchmark: Mapped[bool] = mapped_column(Boolean, default=True)
    resultats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class QuestionBenchmark(Base):
    __tablename__ = "benchmark"
    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    reponse_attendue: Mapped[str | None] = mapped_column(Text, nullable=True)
    medicament_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    perimee: Mapped[bool] = mapped_column(Boolean, default=False)


class Signalement(Base):
    __tablename__ = "signalements"
    id: Mapped[int] = mapped_column(primary_key=True)
    auteur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"))
    type: Mapped[str] = mapped_column(String(30))  # REPONSE_FAUSSE / INFO_MANQUANTE / PRODUIT_ABSENT / AVIS
    consultation_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    medicament_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text)
    note: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prioritaire: Mapped[bool] = mapped_column(Boolean, default=False)
    etat: Mapped[str] = mapped_column(String(20), default="OUVERT")
    suite: Mapped[str | None] = mapped_column(Text, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Paiement(Base):
    __tablename__ = "paiements"
    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"), index=True)
    objet: Mapped[str] = mapped_column(String(60))
    montant: Mapped[int] = mapped_column(Integer)
    operateur: Mapped[str] = mapped_column(String(20))
    telephone: Mapped[str] = mapped_column(String(20))
    etat: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str] = mapped_column(String(60))
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateurs.id"), index=True)
    message: Mapped[str] = mapped_column(Text)
    lue: Mapped[bool] = mapped_column(Boolean, default=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class Journal(Base):
    """Traçabilité des actions sensibles (UC-24)."""

    __tablename__ = "journal"
    id: Mapped[int] = mapped_column(primary_key=True)
    acteur_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


def get_db():
    db = SessionLocale()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def creer_tables() -> None:
    Base.metadata.create_all(moteur)
