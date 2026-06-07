"""
routers/train.py – POST /api/train
Declanșează antrenarea celor 3 modele ML în background.
"""
from __future__ import annotations

import threading
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db, SessionLocal, TrainingRun

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["train"])

# Flag simplu pentru a împiedica rulări simultane
_training_in_progress = False


def _run_training_background(run_id: int) -> None:
    """Funcție executată în thread separat pentru antrenare."""
    global _training_in_progress
    db: Session = SessionLocal()
    try:
        from backend.trainer import train_all_models
        train_all_models(db, run_id)
    except Exception as exc:
        logger.error("Eroare în training background: %s", exc, exc_info=True)
        run = db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
        if run:
            run.status = "error"
            run.error_msg = str(exc)
            db.commit()
    finally:
        _training_in_progress = False
        db.close()


@router.post("/train")
def train(db: Session = Depends(get_db)):
    """
    Pornește antrenarea celor 3 modele (Prophet, XGBoost, ARIMA) în background.
    Returnează imediat ID-ul rulării create.
    """
    global _training_in_progress

    if _training_in_progress:
        raise HTTPException(status_code=409, detail="O rulare de antrenare este deja în curs.")

    # Verificare date disponibile
    from backend.database import ExchangeRate
    count = db.query(ExchangeRate).count()
    if count < 30:
        raise HTTPException(
            status_code=422,
            detail=f"Date insuficiente: {count} înregistrări. Minim 30 necesare."
        )

    # Creează înregistrarea rulării
    run = TrainingRun(status="running")
    db.add(run)
    db.commit()
    db.refresh(run)
    run_id = run.id

    _training_in_progress = True

    # Pornește antrenarea în thread separat (non-blocking)
    t = threading.Thread(target=_run_training_background, args=(run_id,), daemon=True)
    t.start()

    return {
        "message": "Antrenare pornită în background.",
        "run_id": run_id,
        "status": "running",
    }
