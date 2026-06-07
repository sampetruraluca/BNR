"""
agent.py – Agent Gemini cu Tool Calling pentru BNR KRW Forecast

Adaptat din docs/model_utils.py:
  - Monedă: KRW/RON (100 Woni sud-coreeni) în loc de USD/RON
  - Tool nou: trigger_training (POST /api/train)
  - System prompt actualizat
  - Compatibil cu FastAPI (fără __main__ demo)

Flux ReAct:
  1. Utilizatorul trimite mesaj → Gemini decide ce tool să apeleze
  2. Codul local execută funcția → trimite FunctionResponse
  3. Gemini formulează răspunsul final în română
  Pașii 2-3 se repetă maxim 5 iterații.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import requests

from backend.config import BACKEND_URL, GEMINI_API_KEY, CURRENCY, MULTIPLIER

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════════════
# SECȚIUNEA 1: Funcțiile locale (tools)
# ═════════════════════════════════════════════════════════════════════════════

def get_latest_exchange_rate() -> dict[str, Any]:
    """
    Returnează cel mai recent curs KRW/RON din baza de date locală.
    Tool folosit când utilizatorul întreabă despre cursul curent.
    """
    try:
        r = requests.get(f"{BACKEND_URL}/api/rates?limit=1", timeout=10)
        r.raise_for_status()
        rates = r.json()
        if rates:
            latest = rates[-1]
            return {
                "success": True,
                "date": latest["date"],
                "value_per_100": latest["value"],
                "value_per_1": latest.get("value_unit", round(latest["value"] / MULTIPLIER, 8)),
                "currency": f"{CURRENCY}/RON",
                "note": f"Valoarea BNR este pentru {MULTIPLIER} {CURRENCY}",
            }
        return {"success": False, "error": "Nu există date în baza de date."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def get_forecast_summary() -> dict[str, Any]:
    """
    Returnează prognoza curentă și modelul câștigător (cel cu MAE minim).
    Tool folosit când utilizatorul întreabă despre prognoze viitoare.
    """
    try:
        r = requests.get(f"{BACKEND_URL}/api/forecast/latest", timeout=10)
        r.raise_for_status()
        data = r.json()
        if not data:
            return {"success": False, "error": "Nu există prognoze disponibile."}

        forecasts = data.get("forecasts", [])
        # Returnăm doar prognozele pentru zilele viitoare (fără actual_value)
        future = [f for f in forecasts if f.get("actual_value") is None]
        preview = future[:3] if future else forecasts[:3]

        return {
            "success": True,
            "winner_model": data.get("winner_model"),
            "winner_mae": round(data.get("winner_mae", 0), 6),
            "currency": f"100 {CURRENCY}/RON",
            "next_days_preview": [
                {
                    "date": f["forecast_date"],
                    "predicted_per_100": round(f["predicted_value"], 4),
                    "lower_95": round(f["lower_95"], 4) if f.get("lower_95") else None,
                    "upper_95": round(f["upper_95"], 4) if f.get("upper_95") else None,
                }
                for f in preview
            ],
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def get_model_metrics() -> dict[str, Any]:
    """
    Returnează metricile (MAE, RMSE, MAPE) pentru toate modelele din ultima rulare.
    Tool folosit când utilizatorul compară performanța modelelor.
    """
    try:
        r = requests.get(f"{BACKEND_URL}/api/runs?limit=1", timeout=10)
        r.raise_for_status()
        runs = r.json()
        if not runs:
            return {"success": False, "error": "Nu există rulări de antrenare."}

        latest = runs[0]
        return {
            "success": True,
            "run_date": latest.get("run_at", "")[:19].replace("T", " "),
            "status": latest.get("status"),
            "winner": latest.get("winner_model"),
            "winner_mae": latest.get("winner_mae"),
            "currency_note": f"MAE exprimat în RON per 100 {CURRENCY}",
            "models": [
                {
                    "name": res["model_name"],
                    "mae": round(res["mae"], 6),
                    "rmse": round(res["rmse"], 6),
                    "mape_pct": round(res["mape"], 4),
                }
                for res in sorted(latest.get("results", []), key=lambda x: x["mae"])
            ],
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def trigger_scrape(currency_code: str = CURRENCY, start_date: str = "22/02/2020") -> dict[str, Any]:
    """
    Declanșează scraping-ul datelor BNR pentru a actualiza cursurile istorice KRW.
    Tool folosit când utilizatorul cere actualizarea datelor.

    Args:
        currency_code: Codul valutei (default: KRW).
        start_date: Data de start în format DD/MM/YYYY.
    """
    try:
        r = requests.post(
            f"{BACKEND_URL}/api/scrape",
            json={"currency_code": currency_code, "start_date": start_date},
            timeout=60,
        )
        r.raise_for_status()
        return {"success": True, "message": r.json().get("message", "Scraping complet.")}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def trigger_training() -> dict[str, Any]:
    """
    Pornește antrenarea modelelor ML (Prophet, XGBoost, ARIMA) în background.
    Tool folosit când utilizatorul cere reantrenarea sau actualizarea modelelor.
    """
    try:
        r = requests.post(f"{BACKEND_URL}/api/train", timeout=15)
        r.raise_for_status()
        data = r.json()
        return {
            "success": True,
            "message": data.get("message", "Antrenare pornită."),
            "run_id": data.get("run_id"),
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


# ═════════════════════════════════════════════════════════════════════════════
# SECȚIUNEA 2: Registrul de tools
# ═════════════════════════════════════════════════════════════════════════════

TOOL_REGISTRY: dict[str, callable] = {
    "get_latest_exchange_rate": get_latest_exchange_rate,
    "get_forecast_summary": get_forecast_summary,
    "get_model_metrics": get_model_metrics,
    "trigger_scrape": trigger_scrape,
    "trigger_training": trigger_training,
}

TOOLS_SCHEMA = [
    {
        "name": "get_latest_exchange_rate",
        "description": (
            f"Returnează cel mai recent curs {CURRENCY}/RON disponibil în baza de date locală. "
            f"Valoarea este pentru {MULTIPLIER} {CURRENCY} (Woni sud-coreeni), conform publicării BNR. "
            f"Folosește când utilizatorul întreabă despre cursul curent sau ultimul curs disponibil."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_forecast_summary",
        "description": (
            f"Returnează prognoza cursului {CURRENCY}/RON pentru zilele următoare, "
            f"inclusiv modelul ML cu cea mai mică eroare (MAE). "
            f"Folosește când utilizatorul întreabă despre predicții sau evoluție viitoare."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_model_metrics",
        "description": (
            "Returnează metricile de performanță (MAE, RMSE, MAPE) pentru toate modelele "
            "din ultima rulare de antrenare (Prophet, XGBoost, ARIMA). "
            "Folosește când utilizatorul compară modele sau întreabă despre acuratețe."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "trigger_scrape",
        "description": (
            "Declanșează actualizarea datelor istorice BNR prin scraping de pe cursbnr.ro. "
            "Folosește când utilizatorul cere date noi sau actualizarea bazei de date."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "currency_code": {
                    "type": "string",
                    "description": f"Codul valutei (default: '{CURRENCY}').",
                },
                "start_date": {
                    "type": "string",
                    "description": "Data de start în format DD/MM/YYYY (default: '22/02/2020').",
                },
            },
            "required": [],
        },
    },
    {
        "name": "trigger_training",
        "description": (
            "Pornește antrenarea modelelor ML (Prophet, XGBoost, ARIMA) în background. "
            "Folosește când utilizatorul cere reantrenarea modelelor sau actualizarea prognozelor."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]


# ═════════════════════════════════════════════════════════════════════════════
# SECȚIUNEA 3: Executorul de tool calls
# ═════════════════════════════════════════════════════════════════════════════

def execute_tool_call(tool_name: str, tool_args: dict[str, Any]) -> str:
    """
    Execută funcția locală corespunzătoare tool_name cu argumentele primite.
    Returnează un string JSON cu rezultatul.
    """
    func = TOOL_REGISTRY.get(tool_name)
    if func is None:
        result = {"error": f"Tool necunoscut: '{tool_name}'"}
    else:
        try:
            result = func(**tool_args)
        except TypeError as exc:
            result = {"error": f"Argumente invalide pentru '{tool_name}': {exc}"}
        except Exception as exc:
            result = {"error": f"Eroare la execuția '{tool_name}': {exc}"}

    return json.dumps(result, ensure_ascii=False)


# ═════════════════════════════════════════════════════════════════════════════
# SECȚIUNEA 4: Agentic Loop – Gemini cu Function Calling
# ═════════════════════════════════════════════════════════════════════════════

def run_bnr_agent(user_message: str, verbose: bool = False) -> str:
    """
    Rulează agentul Gemini care poate apela tools locale pentru a răspunde.

    Flux ReAct:
        User message → Gemini gândește → FunctionCall?
            DA  → execute_tool_call() → FunctionResponse → repetă
            NU  → returnează textul final în română

    Args:
        user_message: Întrebarea utilizatorului în limbaj natural.
        verbose: Dacă True, loghează pașii intermediari.

    Returns:
        Răspunsul final al agentului.
    """
    try:
        import google.generativeai as genai
        from google.generativeai.types import FunctionDeclaration, Tool
    except ImportError:
        raise ImportError("Instalează: pip install google-generativeai")

    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY nu este setată.")

    genai.configure(api_key=GEMINI_API_KEY)

    function_declarations = [
        FunctionDeclaration(
            name=tool["name"],
            description=tool["description"],
            parameters=tool["parameters"],
        )
        for tool in TOOLS_SCHEMA
    ]

    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        tools=[Tool(function_declarations=function_declarations)],
        system_instruction=(
            f"Ești un asistent specializat în analiza cursului valutar {CURRENCY}/RON "
            f"furnizat de Banca Națională a României (BNR). "
            f"Valoarea BNR pentru {CURRENCY} se referă la {MULTIPLIER} Woni sud-coreeni, nu la 1 Won. "
            "Folosești tools disponibile pentru a obține date reale din sistem "
            "înainte de a formula răspunsuri. "
            "Răspunde concis, în română, cu date concrete și precizează întotdeauna "
            f"că valorile sunt pentru {MULTIPLIER} {CURRENCY} când menționezi cursul."
        ),
    )

    chat = model.start_chat(enable_automatic_function_calling=False)
    response = chat.send_message(user_message)
    MAX_ITERATIONS = 5

    for iteration in range(MAX_ITERATIONS):
        candidate = response.candidates[0]
        content = candidate.content

        function_calls = [
            part.function_call
            for part in content.parts
            if hasattr(part, "function_call") and part.function_call.name
        ]

        if not function_calls:
            final_text = "".join(
                part.text for part in content.parts if hasattr(part, "text")
            )
            if verbose:
                logger.info("Răspuns final după %d tool call(uri).", iteration)
            return final_text.strip()

        function_responses = []
        for fc in function_calls:
            tool_name = fc.name
            tool_args = dict(fc.args)

            if verbose:
                logger.info("Tool apelat: '%s' cu args: %s", tool_name, tool_args)

            result_json = execute_tool_call(tool_name, tool_args)

            if verbose:
                logger.info("Rezultat: %s", result_json[:300])

            function_responses.append(
                genai.protos.Part(
                    function_response=genai.protos.FunctionResponse(
                        name=tool_name,
                        response={"result": json.loads(result_json)},
                    )
                )
            )

        response = chat.send_message(function_responses)

    return "⚠️ Agentul a depășit numărul maxim de iterații fără un răspuns final."
