# PharmIA

Assistant du médicament : recherche, scan, questions sourcées, vérification de conformité.

```
backend/   API FastAPI (Python 3.12), à déployer sur Render
  app/domaine/         règles métier pures + ports (aucune technologie)
  app/infrastructure/  base de données, IA Groq, recherche, sécurité, données de démo
  app/api/             routes : auth, usager, pro, compte, admin
mobile/    application Expo (React Native + Expo Router), version minimale
render.yaml  déploiement Render (API + PostgreSQL)
```

## Backend en local

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # mettre GROQ_API_KEY
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --env-file .env
.venv/bin/python -m pytest -q   # tests (sans réseau)
```

Documentation interactive : http://localhost:8000/docs

Sans `GROQ_API_KEY`, l'API fonctionne quand même : les réponses restituent les extraits de fiche
tels quels, et la lecture de photo est désactivée.

Comptes de démo (`SEED_DEMO=true`) :
- admin `690000000` / `admin123`
- pharmaciens `691000001` à `691000005` / `pro123`
- usager `677000000` / `usager123`

## Déploiement sur Render

1. Pousser le dépôt sur GitHub.
2. Render → **New → Blueprint** → choisir le dépôt (`render.yaml` crée l'API et la base PostgreSQL).
3. Renseigner `GROQ_API_KEY` et `ADMIN_MOT_DE_PASSE` dans l'onglet Environment.
4. URL de l'API : `https://pharmia-api.onrender.com` (l'offre gratuite se met en veille : premier appel lent).

## Application mobile

```bash
cd mobile
# dans .env : EXPO_PUBLIC_API_URL=https://pharmia-api.onrender.com  (ou http://IP-du-PC:8000)
npx expo start
```

Scanner le QR code avec **Expo Go**. APK : `npx eas-cli@latest build -p android --profile preview`.

Écrans : connexion, recherche, fiche (hors ligne si déjà vue), question à l'assistant, vérification
de la boîte, scan (code-barres ou photo), historique, espace pro (demande de statut, validation des
fiches). Les autres fonctions pro/admin (ajout de fiche, dépréciation, évaluation, tableau de bord)
s'utilisent depuis `/docs`.

## Couverture du cahier d'analyse

| Cas | Route |
|---|---|
| UC-01/02/04 | `POST /auth/inscription`, `/auth/connexion`, `PUT /auth/moi` |
| UC-03 | `POST /auth/demande-pro` |
| UC-05 | `GET /medicaments?q=` |
| UC-06 | `GET /scan/code/{code}`, `POST /scan/photo` |
| UC-07 | `POST /questions` (sources, garde-fous, quota) |
| UC-08 | `POST /verifications` |
| UC-09 | `GET /historique` |
| UC-10/13 | `POST /pro/propositions` (contrôle IA puis pairs) |
| UC-11 | `POST /pro/propositions/{id}/avis` (quorum) |
| UC-12 | `POST /pro/medicaments/{id}/deprecier` (fiche ou lots, alerte aux usagers) |
| UC-14/15/16 | `POST /pro/evaluations`, `PUT /pro/evaluations/{id}`, `GET /pro/evaluations` |
| UC-17 | `POST /signalements` |
| UC-18/19/20 | `POST/GET/DELETE /abonnement` (paiement mobile **simulé**) |
| UC-21 | `/admin/demandes-pro` |
| UC-22 | `GET /admin/tableau-de-bord` |
| UC-23 | `PUT /admin/utilisateurs/{id}`, `/admin/signalements` |
| UC-24 | `GET /admin/journal`, `/admin/export-catalogue`, `DELETE /admin/utilisateurs/{id}` |

Simplifications de prototype : recherche par mots-clés (et non vectorielle), tables créées au
démarrage (pas d'Alembic), paiement simulé, notifications en base (pas de SMS/push).
