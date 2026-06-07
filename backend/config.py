"""
config.py – Constante globale ale aplicației BNR KRW Forecast
"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

# ── Căi de bază ──────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent   # rădăcina proiectului
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
FRONTEND_DIR = BASE_DIR / "frontend"

DATA_DIR.mkdir(exist_ok=True)
MODELS_DIR.mkdir(exist_ok=True)

# ── Variabile de mediu ────────────────────────────────────────────────────────
load_dotenv(BASE_DIR / ".env")

PORT: int = int(os.getenv("PORT", 7772))
DB_PATH: str = str(BASE_DIR / "data.db")
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
BACKEND_URL: str = os.getenv("BNR_BACKEND_URL", f"http://localhost:{PORT}")

# ── Monedă ────────────────────────────────────────────────────────────────────
CURRENCY: str = "KRW"
CURRENCY_LABEL: str = "KRW/RON"
MULTIPLIER: int = 100               # BNR publică cursul pentru 100 KRW
DEFAULT_START_DATE: str = "22/02/2020"

# ── Antrenare ─────────────────────────────────────────────────────────────────
TEST_DAYS: int = 14                 # ultimele N zile = test set
FORECAST_HORIZON: int = 7          # zile prognozate în viitor
CONFIDENCE_LEVEL: float = 0.95     # interval de încredere

# ── Fișiere modele serializate ────────────────────────────────────────────────
PROPHET_MODEL_PATH: str = str(MODELS_DIR / "prophet_model.pkl")
XGBOOST_MODEL_PATH: str = str(MODELS_DIR / "xgboost_model.pkl")
ARIMA_MODEL_PATH: str = str(MODELS_DIR / "arima_model.pkl")

# ── CSV backup ────────────────────────────────────────────────────────────────
CSV_PATH: str = str(DATA_DIR / "krw_ron_rates.csv")

# ── Scraping ──────────────────────────────────────────────────────────────────
BNR_SCRAPE_URL: str = "https://cursbnr.ro/curs-valutar-bnr"
USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
