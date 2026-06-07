"""
routers/forecast.py – GET /api/forecast/latest
Returnează prognoza curentă a modelului câștigător.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db, TrainingRun, Forecast

router = APIRouter(prefix="/api", tags=["forecast"])


@router.get("/forecast/latest")
def get_latest_forecast(db: Session = Depends(get_db)):
    """
    Returnează prognoza generată de modelul câștigător din ultima rulare finalizată.
    """
    # Ultima rulare cu status done
    run = (
        db.query(TrainingRun)
        .filter(TrainingRun.status == "done")
        .order_by(TrainingRun.run_at.desc())
        .first()
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Nu există prognoze disponibile. Rulați mai întâi antrenarea."
        )

    # Prognozele modelului câștigător
    forecasts = (
        db.query(Forecast)
        .filter(
            Forecast.run_id == run.id,
            Forecast.model_name == run.winner_model,
        )
        .order_by(Forecast.forecast_date)
        .all()
    )

    return {
        "run_id": run.id,
        "run_at": run.run_at.isoformat(),
        "winner_model": run.winner_model,
        "winner_mae": round(run.winner_mae, 6) if run.winner_mae else None,
        "forecasts": [f.to_dict() for f in forecasts],
    }
