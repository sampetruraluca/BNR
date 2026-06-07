"""
main.py – Entry point aplicație FastAPI BNR KRW Forecast
Rulare: uvicorn backend.main:app --host 0.0.0.0 --port 7772 --reload
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import PORT, FRONTEND_DIR, CURRENCY, MULTIPLIER
from backend.database import init_db
from backend.routers import rates, scrape, train, runs, forecast, chat

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

# ── App FastAPI ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="BNR KRW Forecast API",
    description=(
        f"API pentru prognoza cursului {CURRENCY}/RON (100 {CURRENCY}) "
        "furnizat de Banca Națională a României. "
        "Proiect master – modele ML: Prophet, XGBoost, ARIMA."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routere API ───────────────────────────────────────────────────────────────
app.include_router(rates.router)
app.include_router(scrape.router)
app.include_router(train.router)
app.include_router(runs.router)
app.include_router(forecast.router)
app.include_router(chat.router)

# ── Fișiere statice (frontend) ────────────────────────────────────────────────
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index():
        index_path = FRONTEND_DIR / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        return {"message": "Frontend nedeployat. Accesați /docs pentru API."}
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {
            "message": "BNR KRW Forecast API",
            "currency": CURRENCY,
            "multiplier": MULTIPLIER,
            "docs": "/docs",
        }


# ── Inițializare la startup ───────────────────────────────────────────────────
@app.on_event("startup")
def on_startup():
    logger.info("Inițializare bază de date...")
    init_db()
    logger.info(
        "✅ BNR KRW Forecast API pornit pe portul %d | Monedă: %s (x%d)",
        PORT, CURRENCY, MULTIPLIER
    )


# ── Endpoint de health check ──────────────────────────────────────────────────
@app.get("/health", tags=["system"])
def health():
    """Verificare stare server."""
    return {"status": "ok", "currency": CURRENCY, "multiplier": MULTIPLIER}
