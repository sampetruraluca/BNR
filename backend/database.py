"""
database.py – SQLAlchemy ORM: modele și sesiune pentru BNR KRW Forecast
"""
from __future__ import annotations

import json
from datetime import datetime, date
from typing import Optional

from sqlalchemy import (
    create_engine, Column, Integer, Float, String,
    Date, DateTime, Text, ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session

from backend.config import DB_PATH

# ── Engine și sesiune ─────────────────────────────────────────────────────────
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # necesar pentru FastAPI async
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Modele ORM ────────────────────────────────────────────────────────────────

class ExchangeRate(Base):
    """Cursurile KRW/RON extrase de la BNR."""
    __tablename__ = "exchange_rates"
    __table_args__ = (UniqueConstraint("date", "currency", name="uq_date_currency"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    date       = Column(Date, nullable=False, index=True)
    currency   = Column(String(10), nullable=False, default="KRW")
    # BNR publică valoarea pentru 100 KRW (ex: 0.3456 RON per 100 KRW)
    value_100  = Column(Float, nullable=False)
    # valoarea unitară = value_100 / 100 (RON per 1 KRW)
    value_unit = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "currency": self.currency,
            "value": self.value_100,       # valoarea BNR (100 KRW)
            "value_unit": self.value_unit, # valoarea pentru 1 KRW
        }


class TrainingRun(Base):
    """O rulare de antrenare a celor 3 modele."""
    __tablename__ = "training_runs"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    run_at       = Column(DateTime, default=datetime.utcnow)
    winner_model = Column(String(50), nullable=True)
    winner_mae   = Column(Float, nullable=True)
    status       = Column(String(20), default="running")  # running / done / error
    error_msg    = Column(Text, nullable=True)

    results   = relationship("ModelResult", back_populates="run", cascade="all, delete-orphan")
    forecasts = relationship("Forecast", back_populates="run", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "run_at": self.run_at.isoformat() if self.run_at else None,
            "winner_model": self.winner_model,
            "winner_mae": round(self.winner_mae, 6) if self.winner_mae else None,
            "status": self.status,
            "error_msg": self.error_msg,
            "results": [r.to_dict() for r in self.results],
        }


class ModelResult(Base):
    """Metricile unui model din cadrul unei rulări."""
    __tablename__ = "model_results"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    run_id     = Column(Integer, ForeignKey("training_runs.id"), nullable=False)
    model_name = Column(String(50), nullable=False)
    mae        = Column(Float, nullable=True)
    rmse       = Column(Float, nullable=True)
    mape       = Column(Float, nullable=True)
    params     = Column(Text, nullable=True)  # JSON cu hiperparametrii optimi

    run = relationship("TrainingRun", back_populates="results")

    def to_dict(self) -> dict:
        return {
            "model_name": self.model_name,
            "mae": round(self.mae, 6) if self.mae is not None else None,
            "rmse": round(self.rmse, 6) if self.rmse is not None else None,
            "mape": round(self.mape, 4) if self.mape is not None else None,
            "params": json.loads(self.params) if self.params else {},
        }


class Forecast(Base):
    """Prognoza unui model pentru o anumită dată."""
    __tablename__ = "forecasts"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    run_id          = Column(Integer, ForeignKey("training_runs.id"), nullable=False)
    model_name      = Column(String(50), nullable=False)
    forecast_date   = Column(Date, nullable=False)
    predicted_value = Column(Float, nullable=False)   # valoare pentru 100 KRW
    lower_95        = Column(Float, nullable=True)
    upper_95        = Column(Float, nullable=True)
    actual_value    = Column(Float, nullable=True)    # NULL pentru zile viitoare

    run = relationship("TrainingRun", back_populates="forecasts")

    def to_dict(self) -> dict:
        return {
            "forecast_date": self.forecast_date.isoformat(),
            "model_name": self.model_name,
            "predicted_value": round(self.predicted_value, 6),
            "lower_95": round(self.lower_95, 6) if self.lower_95 is not None else None,
            "upper_95": round(self.upper_95, 6) if self.upper_95 is not None else None,
            "actual_value": round(self.actual_value, 6) if self.actual_value is not None else None,
        }


# ── Inițializare tabele ───────────────────────────────────────────────────────

def init_db() -> None:
    """Creează toate tabelele dacă nu există deja."""
    Base.metadata.create_all(bind=engine)


# ── Dependency injection pentru FastAPI ──────────────────────────────────────

def get_db():
    """Generator de sesiune SQLAlchemy – folosit cu Depends() în FastAPI."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
