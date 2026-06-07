"""
routers/rates.py – GET /api/rates
Returnează cursurile KRW/RON din baza de date.
"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db, ExchangeRate

router = APIRouter(prefix="/api", tags=["rates"])


@router.get("/rates")
def get_rates(
    limit: Optional[int] = Query(None, ge=1, le=5000, description="Numărul maxim de înregistrări"),
    db: Session = Depends(get_db),
):
    """
    Returnează cursurile KRW/RON, ordonate cronologic.
    Dacă `limit` este specificat, returnează ultimele N înregistrări.
    """
    query = db.query(ExchangeRate).order_by(ExchangeRate.date)
    if limit:
        total = query.count()
        query = query.offset(max(0, total - limit))

    rates = query.all()
    return [r.to_dict() for r in rates]
