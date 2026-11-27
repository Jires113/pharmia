"""Redirige vers backend/app pour que `uvicorn app.main:app` marche aussi depuis la racine (Render)."""

import os

__path__ = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend", "app")]
