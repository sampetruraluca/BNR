"""
routers/runs.py – GET /api/runs
Returnează istoricul rulărilor de antrenare.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db, TrainingRun

router = APIRouter(prefix="/api", tags=["runs"])


@router.get("/runs")
def get_runs(
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Returnează ultimele N rulări de antrenare, ordonate descrescător."""
    runs = (
        db.query(TrainingRun)
        .order_by(TrainingRun.run_at.desc())
        .limit(limit)
        .all()
    )
    return [r.to_dict() for r in runs]
