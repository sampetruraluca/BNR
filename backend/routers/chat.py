"""
routers/chat.py – POST /api/chat
Interfață HTTP pentru agentul Gemini cu tool calling.
"""
from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException

from backend.config import GEMINI_API_KEY

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str


@router.post("/chat")
def chat(request: ChatRequest):
    """
    Trimite un mesaj agentului Gemini și returnează răspunsul în limbaj natural.
    Agentul poate apela tools (get_rates, get_forecast, get_metrics, scrape, train).
    """
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY nu este configurată. Chatbot-ul nu este disponibil."
        )

    if not request.message.strip():
        raise HTTPException(status_code=422, detail="Mesajul nu poate fi gol.")

    try:
        from backend.agent import run_bnr_agent
        answer = run_bnr_agent(request.message)
        return {"response": answer}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Eroare agent: {exc}")
