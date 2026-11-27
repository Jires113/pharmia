from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, compte, pro, usager
from app.config import GROQ_API_KEY
from app.infrastructure.db import SessionLocale, creer_tables
from app.infrastructure.seed import initialiser


@asynccontextmanager
async def demarrage(_app: FastAPI):
    creer_tables()
    with SessionLocale() as db:
        initialiser(db)
    yield


app = FastAPI(title="PharmIA API", version="1.0.0", lifespan=demarrage,
              description="Assistant intelligent du médicament : information, conformité, automédication responsable.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

for module in (auth, usager, pro, compte, admin):
    app.include_router(module.router)


@app.get("/", tags=["Santé"])
def sante():
    return {"service": "PharmIA", "statut": "ok", "ia": "groq" if GROQ_API_KEY else "locale (sans clé)"}
