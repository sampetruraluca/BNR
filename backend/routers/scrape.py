"""
routers/scrape.py – POST /api/scrape
Declanșează scraping-ul cursului KRW de la cursbnr.ro.
"""
from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.scraper import run_scrape
from backend.config import CURRENCY, DEFAULT_START_DATE

router = APIRouter(prefix="/api", tags=["scrape"])


class ScrapeRequest(BaseModel):
    currency_code: str = CURRENCY
    start_date: str = DEFAULT_START_DATE


@router.post("/scrape")
def scrape(request: ScrapeRequest = ScrapeRequest(), db: Session = Depends(get_db)):
    """
    Declanșează scraping-ul datelor BNR pentru valuta specificată.
    Default: KRW, de la 22/02/2020.
    """
    try:
        result = run_scrape(db, request.currency_code, request.start_date)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Eroare scraping: {exc}")
