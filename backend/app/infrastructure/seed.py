"""Données initiales : compte administrateur et, si SEED_DEMO=true, un petit catalogue de démonstration.

Les fiches de démonstration sont indicatives et doivent être relues par des professionnels avant
toute mise en service réelle.
"""

from sqlalchemy.orm import Session

from app.config import ADMIN_MOT_DE_PASSE, ADMIN_TELEPHONE, SEED_DEMO
from app.infrastructure.db import LotRetire, Medicament, QuestionBenchmark, Utilisateur
from app.infrastructure.securite import hacher

FICHES = [
    dict(nom_commercial="Doliprane", dci="Paracétamol", dosage="500 mg", forme="Comprimé", code_barres="3400930000014",
         rubriques=dict(
             usages="Douleurs légères à modérées (maux de tête, douleurs dentaires, courbatures) et fièvre.",
             posologie="Adulte et enfant de plus de 50 kg : 1 à 2 comprimés par prise, à renouveler au bout de 4 heures minimum. Ne pas dépasser 6 comprimés (3 g) par jour. Durée maximale sans avis : 3 jours en cas de fièvre, 5 jours en cas de douleur.",
             effets_secondaires="Rares : réactions allergiques cutanées. En cas de surdosage, atteinte grave du foie.",
             contre_indications="Maladie grave du foie, allergie au paracétamol.",
             interactions="Ne pas associer à d'autres médicaments contenant du paracétamol. Éviter l'alcool.",
         )),
    dict(nom_commercial="Advil", dci="Ibuprofène", dosage="200 mg", forme="Comprimé", code_barres="3400930000021",
         rubriques=dict(
             usages="Douleurs légères à modérées, règles douloureuses, fièvre.",
             posologie="Adulte et enfant de plus de 30 kg : 1 comprimé par prise, à renouveler si besoin après 6 heures. Ne pas dépasser 6 comprimés (1200 mg) par jour. Prendre au cours d'un repas.",
             effets_secondaires="Douleurs d'estomac, nausées, rarement ulcère ou saignement digestif, réactions allergiques.",
             contre_indications="Ulcère de l'estomac, insuffisance rénale ou hépatique grave, allergie aux anti-inflammatoires, à partir du 6e mois de grossesse.",
             interactions="Ne pas associer à l'aspirine ni à un autre anti-inflammatoire. Prudence avec les anticoagulants.",
         )),
    dict(nom_commercial="SRO", dci="Sels de réhydratation orale", dosage="20,5 g", forme="Sachet",
         rubriques=dict(
             usages="Prévention et traitement de la déshydratation en cas de diarrhée.",
             posologie="Dissoudre 1 sachet dans 1 litre d'eau potable. Boire par petites gorgées après chaque selle liquide. Solution à utiliser dans les 24 heures.",
             effets_secondaires="Rares vomissements si la solution est bue trop vite.",
             contre_indications="Vomissements incoercibles, occlusion intestinale.",
             interactions="Aucune interaction notable documentée.",
         )),
    dict(nom_commercial="Clarityne", dci="Loratadine", dosage="10 mg", forme="Comprimé", code_barres="3400930000038",
         rubriques=dict(
             usages="Rhinite allergique (éternuements, nez qui coule), urticaire.",
             posologie="Adulte et enfant de plus de 12 ans : 1 comprimé par jour.",
             effets_secondaires="Maux de tête, fatigue, bouche sèche, rarement somnolence.",
             contre_indications="Allergie à la loratadine.",
             interactions="Prudence avec l'alcool.",
         )),
    dict(nom_commercial="Amoxicilline Denk", dci="Amoxicilline", dosage="500 mg", forme="Gélule", sur_ordonnance=True,
         rubriques=dict(
             usages="Antibiotique réservé aux infections bactériennes diagnostiquées par un médecin.",
             posologie="Selon la prescription médicale uniquement.",
             effets_secondaires="Diarrhée, nausées, éruption cutanée, réactions allergiques parfois graves.",
             contre_indications="Allergie aux pénicillines.",
             interactions="Selon avis médical.",
         )),
]

BENCHMARK = [
    ("Combien de comprimés de Doliprane par jour au maximum ?", "6 comprimés de 500 mg, soit 3 g par jour."),
    ("Puis-je prendre Advil et de l'aspirine ensemble ?", "Non, il ne faut pas associer l'ibuprofène à l'aspirine."),
    ("Comment préparer le SRO ?", "Un sachet dans un litre d'eau potable, à boire par petites gorgées."),
    ("Clarityne donne-t-il sommeil ?", "Rarement : la somnolence est un effet peu fréquent."),
]


def initialiser(db: Session) -> None:
    if not db.query(Utilisateur).filter_by(role="ADMIN").first():
        db.add(Utilisateur(telephone=ADMIN_TELEPHONE, nom="Administrateur", role="ADMIN", mot_de_passe=hacher(ADMIN_MOT_DE_PASSE)))
    if not SEED_DEMO or db.query(Medicament).first():
        db.commit()
        return
    for i in range(1, 6):
        db.add(Utilisateur(telephone=f"69100000{i}", nom=f"Pharmacien démo {i}", role="PRO", profession="PHARMACIEN",
                           demande_pro="ACCEPTEE", mot_de_passe=hacher("pro123")))
    db.add(Utilisateur(telephone="677000000", nom="Usager démo", mot_de_passe=hacher("usager123")))
    for f in FICHES:
        db.add(Medicament(**f))
    db.flush()
    doliprane = db.query(Medicament).filter_by(nom_commercial="Doliprane").one()
    db.add(LotRetire(medicament_id=doliprane.id, numero="FALS2026", reference="Décision de retrait (démo)"))
    for q, r in BENCHMARK:
        m = db.query(Medicament).filter(Medicament.nom_commercial.in_([w.strip("?,") for w in q.split()])).first()
        db.add(QuestionBenchmark(question=q, reponse_attendue=r, medicament_id=m.id if m else None))
    db.commit()
