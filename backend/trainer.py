"""
trainer.py – Antrenare Prophet + XGBoost + ARIMA pentru prognoza KRW/RON

Flux:
  1. Încarcă date din DB
  2. Preprocesare + feature engineering
  3. Train/Test split (ultimele 14 zile = test)
  4. TimeSeriesSplit CV pentru tuning hiperparametri
  5. Antrenare finală pe tot train set-ul
  6. Evaluare pe test set
  7. Selecție câștigător (MAE minim)
  8. Salvare modele + forecasting pe FORECAST_HORIZON zile viitoare
"""
from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.config import (
    TEST_DAYS, FORECAST_HORIZON, CONFIDENCE_LEVEL,
    PROPHET_MODEL_PATH, XGBOOST_MODEL_PATH, ARIMA_MODEL_PATH,
    CURRENCY,
)
from backend.database import ExchangeRate, TrainingRun, ModelResult, Forecast

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════════════
# 1. Încărcare și preprocesare date
# ═════════════════════════════════════════════════════════════════════════════

def load_data(db: Session) -> pd.DataFrame:
    """Încarcă toate cursurile KRW din DB într-un DataFrame indexat pe dată."""
    rates = (
        db.query(ExchangeRate)
        .filter(ExchangeRate.currency == CURRENCY)
        .order_by(ExchangeRate.date)
        .all()
    )
    if not rates:
        raise ValueError("Nu există date în baza de date. Rulați scraping-ul mai întâi.")

    df = pd.DataFrame([
        {"date": r.date, "value": r.value_100}
        for r in rates
    ])
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date").sort_index()

    # Reindexare pe zile calendaristice + forward fill pentru weekend/sărbători
    full_range = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full_range).fillna(method="ffill").fillna(method="bfill")
    df.index.name = "date"

    logger.info("Date încărcate: %d rânduri (%s → %s)", len(df), df.index.min().date(), df.index.max().date())
    return df


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Feature engineering pentru XGBoost: lag-uri + medii mobile + date features."""
    df = df.copy()
    df["lag_1"] = df["value"].shift(1)
    df["lag_2"] = df["value"].shift(2)
    df["lag_3"] = df["value"].shift(3)
    df["lag_5"] = df["value"].shift(5)
    df["lag_7"] = df["value"].shift(7)
    df["rolling_mean_7"]  = df["value"].shift(1).rolling(7).mean()
    df["rolling_mean_14"] = df["value"].shift(1).rolling(14).mean()
    df["rolling_std_7"]   = df["value"].shift(1).rolling(7).std()
    df["day_of_week"] = df.index.dayofweek
    df["month"] = df.index.month
    df["day_of_month"] = df.index.day
    return df.dropna()


def train_test_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Împarte DataFrame în train și test (ultimele TEST_DAYS zile)."""
    # Folosim doar zilele de tranzacționare (luăm datele originale, nu reindexate)
    original_dates = df[df["value"] == df["value"].shift(0)].index  # toate datele
    split_idx = -TEST_DAYS
    train = df.iloc[:split_idx]
    test  = df.iloc[split_idx:]
    logger.info(
        "Split: train=%d rânduri (→%s), test=%d rânduri (%s→%s)",
        len(train), train.index[-1].date(),
        len(test), test.index[0].date(), test.index[-1].date()
    )
    return train, test


# ═════════════════════════════════════════════════════════════════════════════
# 2. Antrenare Prophet
# ═════════════════════════════════════════════════════════════════════════════

def train_prophet(train: pd.DataFrame, test: pd.DataFrame) -> dict[str, Any]:
    """Antrenează Prophet și returnează predicțiile pe test set + CI."""
    try:
        from prophet import Prophet
    except ImportError:
        raise ImportError(
            "Prophet nu este instalat. Rulați: pip install prophet\n"
            "Pe Windows poate fi necesar: conda install -c conda-forge prophet"
        )

    # Prophet necesită coloane 'ds' și 'y'
    train_df = train.reset_index().rename(columns={"date": "ds", "value": "y"})

    model = Prophet(
        interval_width=CONFIDENCE_LEVEL,
        yearly_seasonality=True,
        weekly_seasonality=True,
        daily_seasonality=False,
        changepoint_prior_scale=0.05,
    )
    model.fit(train_df)

    # Generează predicții pe test set
    future_test = pd.DataFrame({"ds": test.index})
    forecast_test = model.predict(future_test)

    preds = forecast_test["yhat"].values
    lower = forecast_test["yhat_lower"].values
    upper = forecast_test["yhat_upper"].values
    actuals = test["value"].values

    # Prognoze forward (FORECAST_HORIZON zile după ultimul din test)
    last_date = test.index[-1]
    future_dates = pd.date_range(last_date + timedelta(days=1), periods=FORECAST_HORIZON, freq="D")
    future_df = pd.DataFrame({"ds": future_dates})
    forecast_future = model.predict(future_df)

    # Salvare model
    joblib.dump(model, PROPHET_MODEL_PATH)
    logger.info("Model Prophet salvat: %s", PROPHET_MODEL_PATH)

    return {
        "model": model,
        "preds": preds,
        "lower": lower,
        "upper": upper,
        "actuals": actuals,
        "test_dates": test.index,
        "future_dates": future_dates,
        "future_preds": forecast_future["yhat"].values,
        "future_lower": forecast_future["yhat_lower"].values,
        "future_upper": forecast_future["yhat_upper"].values,
        "params": {
            "changepoint_prior_scale": 0.05,
            "yearly_seasonality": True,
            "weekly_seasonality": True,
        },
    }


# ═════════════════════════════════════════════════════════════════════════════
# 3. Antrenare XGBoost
# ═════════════════════════════════════════════════════════════════════════════

def train_xgboost(train: pd.DataFrame, test: pd.DataFrame) -> dict[str, Any]:
    """Antrenează XGBoost cu feature engineering și TimeSeriesSplit CV."""
    from xgboost import XGBRegressor
    from sklearn.model_selection import TimeSeriesSplit, GridSearchCV

    FEATURE_COLS = ["lag_1", "lag_2", "lag_3", "lag_5", "lag_7",
                    "rolling_mean_7", "rolling_mean_14", "rolling_std_7",
                    "day_of_week", "month", "day_of_month"]

    # Feature engineering pe tot dataset-ul
    full_df = build_features(pd.concat([train, test]))
    train_fe = full_df.iloc[:len(train) - 7]  # -7 pentru a absorbi NaN-urile din features
    test_fe  = full_df.iloc[len(train_fe):]

    # Aliniere la lungimea test set-ului original
    test_fe = test_fe.tail(len(test))

    X_train = train_fe[FEATURE_COLS]
    y_train = train_fe["value"]
    X_test  = test_fe[FEATURE_COLS]
    y_test  = test_fe["value"]

    # Grid search cu TimeSeriesSplit
    tscv = TimeSeriesSplit(n_splits=5)
    param_grid = {
        "n_estimators": [100, 200],
        "max_depth": [3, 5],
        "learning_rate": [0.05, 0.1],
        "subsample": [0.8],
    }

    base_model = XGBRegressor(random_state=42, objective="reg:squarederror")
    gs = GridSearchCV(
        base_model, param_grid, cv=tscv,
        scoring="neg_mean_absolute_error",
        n_jobs=-1, verbose=0,
    )
    gs.fit(X_train, y_train)
    best_params = gs.best_params_
    logger.info("XGBoost best params: %s", best_params)

    # Antrenare finală cu parametrii optimi
    final_model = XGBRegressor(**best_params, random_state=42, objective="reg:squarederror")
    final_model.fit(X_train, y_train)

    preds = final_model.predict(X_test)

    # Interval de predicție: bootstrap simplu pe reziduuri din CV
    residuals = y_train.values - gs.predict(X_train) if hasattr(gs, "predict") else (y_train.values - final_model.predict(X_train))
    std_resid = np.std(residuals)
    z_95 = 1.96
    lower = preds - z_95 * std_resid
    upper = preds + z_95 * std_resid

    # Prognoze forward (iterative one-step-ahead)
    future_dates = pd.date_range(
        test_fe.index[-1] + timedelta(days=1),
        periods=FORECAST_HORIZON, freq="D"
    )
    future_preds = []
    future_lower = []
    future_upper = []

    # Recreăm un buffer cu ultimele valori pentru lag features
    history_values = list(full_df["value"].values[-30:])
    history_rolling = list(full_df["value"].values[-30:])

    for i, fdate in enumerate(future_dates):
        lag1 = history_values[-1]
        lag2 = history_values[-2]
        lag3 = history_values[-3]
        lag5 = history_values[-5]
        lag7 = history_values[-7]
        rm7  = np.mean(history_values[-7:])
        rm14 = np.mean(history_values[-14:])
        std7 = np.std(history_values[-7:])

        X_fut = pd.DataFrame([{
            "lag_1": lag1, "lag_2": lag2, "lag_3": lag3,
            "lag_5": lag5, "lag_7": lag7,
            "rolling_mean_7": rm7, "rolling_mean_14": rm14, "rolling_std_7": std7,
            "day_of_week": fdate.dayofweek,
            "month": fdate.month,
            "day_of_month": fdate.day,
        }])

        pred_val = float(final_model.predict(X_fut)[0])
        future_preds.append(pred_val)
        future_lower.append(pred_val - z_95 * std_resid)
        future_upper.append(pred_val + z_95 * std_resid)
        history_values.append(pred_val)

    # Salvare model + metadate features
    joblib.dump({"model": final_model, "feature_cols": FEATURE_COLS, "std_resid": std_resid},
                XGBOOST_MODEL_PATH)
    logger.info("Model XGBoost salvat: %s", XGBOOST_MODEL_PATH)

    return {
        "model": final_model,
        "preds": preds,
        "lower": lower,
        "upper": upper,
        "actuals": y_test.values,
        "test_dates": test_fe.index,
        "future_dates": future_dates,
        "future_preds": np.array(future_preds),
        "future_lower": np.array(future_lower),
        "future_upper": np.array(future_upper),
        "params": best_params,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 4. Antrenare ARIMA
# ═════════════════════════════════════════════════════════════════════════════

def train_arima(train: pd.DataFrame, test: pd.DataFrame) -> dict[str, Any]:
    """Antrenează ARIMA cu auto_arima pentru selecție automată (p,d,q)."""
    try:
        import pmdarima as pm
    except ImportError:
        raise ImportError("Rulați: pip install pmdarima")

    train_values = train["value"].values

    logger.info("auto_arima în curs (poate dura câteva minute)...")
    model = pm.auto_arima(
        train_values,
        start_p=0, max_p=5,
        start_q=0, max_q=5,
        d=None,           # detectare automată prin test ADF
        seasonal=True,
        m=5,              # sezonalitate săptămânală (5 zile lucrătoare)
        D=None,
        start_P=0, max_P=2,
        start_Q=0, max_Q=2,
        information_criterion="aic",
        stepwise=True,
        suppress_warnings=True,
        error_action="ignore",
        n_jobs=-1,
    )

    logger.info("ARIMA order: %s, seasonal: %s", model.order, model.seasonal_order)

    # Predicții pe test set (one-step-ahead rolling)
    preds = []
    lower = []
    upper = []
    history = list(train_values)

    for _ in range(len(test)):
        fc, conf_int = model.predict(n_periods=1, return_conf_int=True, alpha=1 - CONFIDENCE_LEVEL)
        preds.append(float(fc[0]))
        lower.append(float(conf_int[0][0]))
        upper.append(float(conf_int[0][1]))
        # Adaugă valoarea reală la history pentru next step (walk-forward)
        history.append(test["value"].values[len(preds) - 1])
        model.update(np.array([test["value"].values[len(preds) - 1]]))

    # Prognoze forward
    future_fc, future_conf = model.predict(
        n_periods=FORECAST_HORIZON,
        return_conf_int=True,
        alpha=1 - CONFIDENCE_LEVEL,
    )
    last_date = test.index[-1]
    future_dates = pd.date_range(last_date + timedelta(days=1), periods=FORECAST_HORIZON, freq="D")

    joblib.dump(model, ARIMA_MODEL_PATH)
    logger.info("Model ARIMA salvat: %s", ARIMA_MODEL_PATH)

    return {
        "model": model,
        "preds": np.array(preds),
        "lower": np.array(lower),
        "upper": np.array(upper),
        "actuals": test["value"].values,
        "test_dates": test.index,
        "future_dates": future_dates,
        "future_preds": future_fc,
        "future_lower": future_conf[:, 0],
        "future_upper": future_conf[:, 1],
        "params": {
            "order": str(model.order),
            "seasonal_order": str(model.seasonal_order),
            "aic": round(model.aic(), 4),
        },
    }


# ═════════════════════════════════════════════════════════════════════════════
# 5. Evaluare și salvare în DB
# ═════════════════════════════════════════════════════════════════════════════

def compute_metrics(actuals: np.ndarray, preds: np.ndarray) -> dict[str, float]:
    """Calculează MAE, RMSE, MAPE."""
    mae  = float(np.mean(np.abs(actuals - preds)))
    rmse = float(np.sqrt(np.mean((actuals - preds) ** 2)))
    # MAPE cu protecție la zero
    nonzero = actuals != 0
    mape = float(np.mean(np.abs((actuals[nonzero] - preds[nonzero]) / actuals[nonzero])) * 100)
    return {"mae": mae, "rmse": rmse, "mape": mape}


def save_results(
    db: Session,
    run_id: int,
    model_name: str,
    metrics: dict,
    params: dict,
    result: dict,
) -> None:
    """Salvează metricile și prognozele în DB."""
    # Salvare metrici
    mr = ModelResult(
        run_id=run_id,
        model_name=model_name,
        mae=metrics["mae"],
        rmse=metrics["rmse"],
        mape=metrics["mape"],
        params=json.dumps(params, default=str),
    )
    db.add(mr)

    # Salvare prognoze retroactive (test set)
    for i, (dt, pred, lo, hi, actual) in enumerate(zip(
        result["test_dates"],
        result["preds"],
        result["lower"],
        result["upper"],
        result["actuals"],
    )):
        fc = Forecast(
            run_id=run_id,
            model_name=model_name,
            forecast_date=dt.date() if hasattr(dt, "date") else dt,
            predicted_value=float(pred),
            lower_95=float(lo),
            upper_95=float(hi),
            actual_value=float(actual),
        )
        db.add(fc)

    # Salvare prognoze forward (zile viitoare)
    for dt, pred, lo, hi in zip(
        result["future_dates"],
        result["future_preds"],
        result["future_lower"],
        result["future_upper"],
    ):
        fc = Forecast(
            run_id=run_id,
            model_name=model_name,
            forecast_date=dt.date() if hasattr(dt, "date") else dt,
            predicted_value=float(pred),
            lower_95=float(lo),
            upper_95=float(hi),
            actual_value=None,  # dată viitoare
        )
        db.add(fc)

    db.commit()


# ═════════════════════════════════════════════════════════════════════════════
# 6. Funcția principală: antrenează toate modelele
# ═════════════════════════════════════════════════════════════════════════════

def train_all_models(db: Session, run_id: int) -> None:
    """
    Orchestrează antrenarea tuturor modelelor și actualizează TrainingRun în DB.
    Apelată din routers/train.py în background thread.
    """
    logger.info("=== Antrenare pornită (run_id=%d) ===", run_id)

    try:
        # 1. Date
        df = load_data(db)
        train, test = train_test_split(df)

        results_summary: list[tuple[str, float]] = []  # (model_name, mae)

        # 2. Prophet
        logger.info("--- Antrenare Prophet ---")
        try:
            r_prophet = train_prophet(train, test)
            m_prophet = compute_metrics(r_prophet["actuals"], r_prophet["preds"])
            save_results(db, run_id, "Prophet", m_prophet, r_prophet["params"], r_prophet)
            results_summary.append(("Prophet", m_prophet["mae"]))
            logger.info("Prophet MAE=%.6f RMSE=%.6f MAPE=%.2f%%",
                        m_prophet["mae"], m_prophet["rmse"], m_prophet["mape"])
        except Exception as exc:
            logger.error("Prophet a eșuat: %s", exc, exc_info=True)
            save_results(db, run_id, "Prophet",
                         {"mae": 9999, "rmse": 9999, "mape": 9999}, {}, _empty_result(test))

        # 3. XGBoost
        logger.info("--- Antrenare XGBoost ---")
        try:
            r_xgb = train_xgboost(train, test)
            m_xgb = compute_metrics(r_xgb["actuals"], r_xgb["preds"])
            save_results(db, run_id, "XGBoost", m_xgb, r_xgb["params"], r_xgb)
            results_summary.append(("XGBoost", m_xgb["mae"]))
            logger.info("XGBoost MAE=%.6f RMSE=%.6f MAPE=%.2f%%",
                        m_xgb["mae"], m_xgb["rmse"], m_xgb["mape"])
        except Exception as exc:
            logger.error("XGBoost a eșuat: %s", exc, exc_info=True)
            save_results(db, run_id, "XGBoost",
                         {"mae": 9999, "rmse": 9999, "mape": 9999}, {}, _empty_result(test))

        # 4. ARIMA
        logger.info("--- Antrenare ARIMA ---")
        try:
            r_arima = train_arima(train, test)
            m_arima = compute_metrics(r_arima["actuals"], r_arima["preds"])
            save_results(db, run_id, "ARIMA", m_arima, r_arima["params"], r_arima)
            results_summary.append(("ARIMA", m_arima["mae"]))
            logger.info("ARIMA MAE=%.6f RMSE=%.6f MAPE=%.2f%%",
                        m_arima["mae"], m_arima["rmse"], m_arima["mape"])
        except Exception as exc:
            logger.error("ARIMA a eșuat: %s", exc, exc_info=True)
            save_results(db, run_id, "ARIMA",
                         {"mae": 9999, "rmse": 9999, "mape": 9999}, {}, _empty_result(test))

        # 5. Selecție câștigător
        if results_summary:
            winner_name, winner_mae = min(results_summary, key=lambda x: x[1])
        else:
            winner_name, winner_mae = "N/A", 9999.0

        # 6. Actualizare TrainingRun
        run = db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
        if run:
            run.winner_model = winner_name
            run.winner_mae = winner_mae
            run.status = "done"
            db.commit()

        logger.info(
            "=== Antrenare completă: câștigător=%s (MAE=%.6f) ===",
            winner_name, winner_mae
        )

    except Exception as exc:
        logger.error("Eroare fatală în antrenare: %s", exc, exc_info=True)
        run = db.query(TrainingRun).filter(TrainingRun.id == run_id).first()
        if run:
            run.status = "error"
            run.error_msg = str(exc)
            db.commit()
        raise


def _empty_result(test: pd.DataFrame) -> dict:
    """Rezultat gol pentru modelele care eșuează, cu zero-uri."""
    n = len(test)
    last_date = test.index[-1]
    future_dates = pd.date_range(last_date + timedelta(days=1), periods=FORECAST_HORIZON, freq="D")
    return {
        "test_dates": test.index,
        "preds": np.zeros(n),
        "lower": np.zeros(n),
        "upper": np.zeros(n),
        "actuals": test["value"].values,
        "future_dates": future_dates,
        "future_preds": np.zeros(FORECAST_HORIZON),
        "future_lower": np.zeros(FORECAST_HORIZON),
        "future_upper": np.zeros(FORECAST_HORIZON),
    }
