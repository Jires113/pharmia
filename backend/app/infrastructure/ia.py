"""Adaptateurs IA : Groq si GROQ_API_KEY est défini, sinon version locale simple.

Implémente les ports GenerateurReponse, JugeFiche et LecteurImage.
"""

import base64
import json
import logging

import groq

from app.config import GROQ_API_KEY, MODELE_IA, MODELE_VISION
from app.domaine.entites import Extrait, Reponse

log = logging.getLogger("pharmia.ia")


class IAIndisponible(Exception):
    pass


def _appeler_groq(systeme: str, contenu, modele: str = MODELE_IA, max_tokens: int = 1500) -> dict:
    """Appel unique à Groq en mode JSON. Le format attendu est décrit dans le message système."""
    client = groq.Groq(api_key=GROQ_API_KEY, timeout=60.0)
    try:
        rep = client.chat.completions.create(
            model=modele,
            messages=[{"role": "system", "content": systeme}, {"role": "user", "content": contenu}],
            response_format={"type": "json_object"},
            temperature=0.1,
            max_tokens=max_tokens,
        )
        return json.loads(rep.choices[0].message.content or "{}")
    except groq.APIError as e:
        log.error("Erreur IA : %s", e)
        raise IAIndisponible("Le moteur IA est momentanément indisponible.") from e
    except json.JSONDecodeError as e:
        raise IAIndisponible("Réponse du moteur IA illisible.") from e


# ---------------- Génération de réponse (UC-07) ----------------

SYSTEME_REPONSE = """Tu es PharmIA, assistant d'information sur les médicaments pour le grand public au Cameroun.
- Réponds UNIQUEMENT avec les extraits fournis (fiches validées par des professionnels). N'ajoute rien d'autre.
- Si les extraits ne suffisent pas, mets "trouve" à false.
- Mets dans "sources" les identifiants entre crochets des extraits utilisés (ex. "3:posologie").
- Pas de diagnostic. Signale les interactions documentées si plusieurs médicaments sont cités.
- Français simple, phrases courtes, 100 mots maximum.
Réponds uniquement en JSON : {"trouve": bool, "reponse": "texte", "sources": ["id", ...]}"""


class GenerateurGroq:
    def generer(self, question: str, extraits: list[Extrait], contexte: list[dict]) -> Reponse:
        blocs = "\n".join(f"[{e.reference}] {e.texte}" for e in extraits)
        histo = "".join(f"Q: {c.get('question')}\nR: {c.get('reponse')}\n" for c in contexte[-3:])
        invite = (
            f"<extraits>\n{blocs}\n</extraits>\n"
            + (f"<echange_precedent>\n{histo}</echange_precedent>\n" if histo else "")
            + f"<question>{question}</question>"
        )
        sortie = _appeler_groq(SYSTEME_REPONSE, invite)
        if not sortie.get("trouve"):
            return Reponse.sans_source()
        return Reponse(str(sortie.get("reponse", "")), sources=[str(s).strip("[] ") for s in sortie.get("sources", [])])


class GenerateurLocal:
    """Sans clé IA : restitue les deux extraits les plus pertinents, tels quels."""

    def generer(self, question: str, extraits: list[Extrait], contexte: list[dict]) -> Reponse:
        meilleurs = extraits[:2]
        return Reponse("\n\n".join(e.texte for e in meilleurs), sources=[e.reference for e in meilleurs])


# ---------------- Juge automatique des fiches (UC-10/11) ----------------

SYSTEME_JUGE = """Tu contrôles une fiche médicament soumise par un professionnel de santé, destinée au grand public.
Relève les incohérences (posologie / dosage, contre-indications ou effets majeurs manquants, statut de
prescription douteux). Une phrase courte par incohérence. Liste vide si la fiche est cohérente.
Réponds uniquement en JSON : {"incoherences": ["...", ...]}"""


def _controles_simples(fiche: dict) -> list[str]:
    rubriques = fiche.get("rubriques", {})
    return [f"Rubrique « {r} » manquante ou trop courte."
            for r in ("usages", "posologie", "effets_secondaires", "contre_indications")
            if len((rubriques.get(r) or "").strip()) < 10]


class JugeGroq:
    def examiner(self, fiche: dict) -> list[str]:
        problemes = _controles_simples(fiche)
        try:
            sortie = _appeler_groq(SYSTEME_JUGE, json.dumps(fiche, ensure_ascii=False))
            problemes += [str(p) for p in sortie.get("incoherences", [])]
        except IAIndisponible:
            problemes.append("Contrôle IA indisponible : seuls les contrôles simples ont été faits.")
        return problemes


class JugeLocal:
    def examiner(self, fiche: dict) -> list[str]:
        return _controles_simples(fiche)


# ---------------- Lecture du conditionnement (UC-06) ----------------

SYSTEME_OCR = """Lis la photo d'une boîte de médicament. Recopie ce qui est imprimé, sans deviner.
Date de péremption au format AAAA-MM-JJ (dernier jour du mois si seul le mois est indiqué). null si illisible.
Réponds uniquement en JSON : {"nom": str|null, "dosage": str|null, "numero_lot": str|null,
"date_peremption": str|null, "code_barres": str|null}"""


class LecteurGroq:
    def lire(self, image: bytes, type_media: str) -> dict:
        url = f"data:{type_media};base64,{base64.standard_b64encode(image).decode()}"
        contenu = [
            {"type": "text", "text": "Lis ce conditionnement."},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        return _appeler_groq(SYSTEME_OCR, contenu, modele=MODELE_VISION, max_tokens=500)


class LecteurLocal:
    def lire(self, image: bytes, type_media: str) -> dict:
        raise IAIndisponible("Lecture de photo non configurée : scannez le code-barres ou saisissez le nom.")


def generateur():
    return GenerateurGroq() if GROQ_API_KEY else GenerateurLocal()


def juge():
    return JugeGroq() if GROQ_API_KEY else JugeLocal()


def lecteur():
    return LecteurGroq() if GROQ_API_KEY else LecteurLocal()
