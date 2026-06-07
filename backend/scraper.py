"""
scraper.py – Extrage cursul KRW/RON de la cursbnr.ro și salvează în DB + CSV

Notă: BNR publică cursul KRW pentru 100 unități (MULTIPLIER = 100).
      value_100 = valoarea publicată (RON per 100 KRW)
      value_unit = value_100 / 100 (RON per 1 KRW)
"""
from __future__ import annotations

import csv
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.config import (
    BNR_SCRAPE_URL, USER_AGENT, CURRENCY, MULTIPLIER,
    DEFAULT_START_DATE, CSV_PATH
)
from backend.database import ExchangeRate

logger = logging.getLogger(__name__)


def _parse_date(date_str: str) -> Optional[date]:
    """Parsează un string de dată în formatul BNR (DD.MM.YYYY sau YYYY-MM-DD)."""
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except ValueError:
            continue
    logger.warning("Nu pot parsa data: %s", date_str)
    return None


def _parse_value(val_str: str) -> Optional[float]:
    """Convertește string cu virgulă sau punct zecimal în float."""
    try:
        cleaned = val_str.strip().replace(",", ".")
        return float(cleaned) if cleaned and cleaned != "-" else None
    except (ValueError, AttributeError):
        return None


def fetch_rates(
    currency_code: str = CURRENCY,
    start_date: str = DEFAULT_START_DATE,
) -> list[dict]:
    """
    Face POST la cursbnr.ro și extrage toate ratele KRW din tabelul HTML.

    Returns:
        Listă de dicționare cu cheile: date, value_100, value_unit
    """
    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": BNR_SCRAPE_URL,
    }
    payload = {
        "currency": currency_code,
        "dataStart": start_date,
    }

    logger.info("Scraping %s de la %s (start=%s) ...", currency_code, BNR_SCRAPE_URL, start_date)

    try:
        response = requests.post(
            BNR_SCRAPE_URL,
            data=payload,
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        logger.error("Eroare HTTP la scraping: %s", exc)
        raise

    soup = BeautifulSoup(response.text, "html.parser")
    table = soup.find("table", {"id": "table-currencies"})

    if table is None:
        # încearcă orice tabel ca fallback
        table = soup.find("table")
        if table is None:
            raise ValueError("Nu s-a găsit tabelul de cursuri în răspunsul HTML.")

    # ── Extrage header ────────────────────────────────────────────────────────
    thead = table.find("thead")
    headers_row = []
    if thead:
        for th in thead.find_all(["th", "td"]):
            headers_row.append(th.get_text(strip=True))
    logger.debug("Header tabel: %s", headers_row)

    # Identifică indicii coloanelor Data și valuta
    date_col_idx = None
    value_col_idx = None
    for i, h in enumerate(headers_row):
        h_upper = h.upper()
        if "DATA" in h_upper or "DATE" in h_upper:
            date_col_idx = i
        if currency_code.upper() in h_upper:
            value_col_idx = i

    # Dacă nu găsim prin header, presupunem col 0 = dată, col 1 = valoare
    if date_col_idx is None:
        date_col_idx = 0
    if value_col_idx is None:
        value_col_idx = 1

    logger.debug("Coloane detectate: data=%d, valoare=%d", date_col_idx, value_col_idx)

    # ── Extrage rânduri de date ───────────────────────────────────────────────
    tbody = table.find("tbody") or table
    rows = tbody.find_all("tr")

    records: list[dict] = []
    for row in rows:
        cells = row.find_all(["td", "th"])
        if len(cells) < max(date_col_idx, value_col_idx) + 1:
            continue

        date_text = cells[date_col_idx].get_text(strip=True)
        value_text = cells[value_col_idx].get_text(strip=True)

        parsed_date = _parse_date(date_text)
        parsed_value = _parse_value(value_text)

        if parsed_date is None or parsed_value is None or parsed_value <= 0:
            continue

        records.append({
            "date": parsed_date,
            "value_100": parsed_value,
            "value_unit": round(parsed_value / MULTIPLIER, 8),
        })

    logger.info("Extrase %d înregistrări pentru %s", len(records), currency_code)
    return records


def save_to_db(db: Session, records: list[dict]) -> int:
    """
    Salvează înregistrările în DB cu INSERT OR IGNORE (evită duplicate).

    Returns:
        Numărul de rânduri noi inserate.
    """
    if not records:
        return 0

    inserted = 0
    for rec in records:
        existing = (
            db.query(ExchangeRate)
            .filter(ExchangeRate.date == rec["date"], ExchangeRate.currency == CURRENCY)
            .first()
        )
        if existing is None:
            db.add(ExchangeRate(
                date=rec["date"],
                currency=CURRENCY,
                value_100=rec["value_100"],
                value_unit=rec["value_unit"],
            ))
            inserted += 1

    db.commit()
    logger.info("Inserate %d rânduri noi în DB.", inserted)
    return inserted


def export_csv(db: Session) -> str:
    """Exportă toate ratele din DB într-un CSV de backup."""
    rates = db.query(ExchangeRate).order_by(ExchangeRate.date).all()
    path = Path(CSV_PATH)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "currency", "value_100", "value_unit"])
        for r in rates:
            writer.writerow([r.date.isoformat(), r.currency, r.value_100, r.value_unit])

    logger.info("CSV exportat: %s (%d rânduri)", path, len(rates))
    return str(path)


def run_scrape(
    db: Session,
    currency_code: str = CURRENCY,
    start_date: str = DEFAULT_START_DATE,
) -> dict:
    """
    Scraping complet prin iterare pe ferestre de 6 luni (cursbnr.ro returnează
    maxim ~1 lună per request). Colectează date din start_date până azi.

    Returns:
        Dict cu: message, new_records, total_records
    """
    import time
    from datetime import timedelta

    # Parsare dată de start
    start_dt = None
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            start_dt = datetime.strptime(start_date, fmt).date()
            break
        except ValueError:
            continue
    if start_dt is None:
        raise ValueError(f"Nu pot parsa data de start: {start_date}")

    today = date.today()
    all_records: list[dict] = []

    # Împarte intervalul în ferestre de 6 luni
    window_start = start_dt
    while window_start <= today:
        window_end = min(
            date(window_start.year + (window_start.month + 5) // 12,
                 (window_start.month + 5) % 12 or 12,
                 1),
            today
        )
        # Format payload
        ws_str = window_start.strftime("%d/%m/%Y")
        we_str = window_end.strftime("%d/%m/%Y")

        logger.info("Scraping fereastră: %s → %s", ws_str, we_str)
        try:
            chunk = _fetch_window(currency_code, ws_str, we_str)
            all_records.extend(chunk)
            logger.info("  → %d înregistrări extrase", len(chunk))
        except Exception as exc:
            logger.warning("Eroare la fereastra %s→%s: %s", ws_str, we_str, exc)

        # Avansează cu 6 luni
        m = window_start.month + 6
        y = window_start.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        window_start = date(y, m, 1)
        time.sleep(0.5)  # politicos față de server

    # Deduplicare în memorie
    seen: set[date] = set()
    unique_records: list[dict] = []
    for rec in all_records:
        if rec["date"] not in seen:
            seen.add(rec["date"])
            unique_records.append(rec)

    new_count = save_to_db(db, unique_records)
    csv_path = export_csv(db)
    total = db.query(ExchangeRate).count()

    return {
        "message": f"Scraping complet. {new_count} înregistrări noi din {len(unique_records)} extrase ({len(all_records)} brute).",
        "new_records": new_count,
        "total_records": total,
        "csv_path": csv_path,
    }


def _fetch_window(currency_code: str, date_start: str, date_end: str) -> list[dict]:
    """Extrage cursurile dintr-o fereastră de timp specificată (start + end)."""
    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": BNR_SCRAPE_URL,
    }
    payload = {
        "currency": currency_code,
        "dataStart": date_start,
        "dataEnd": date_end,
    }

    response = requests.post(BNR_SCRAPE_URL, data=payload, headers=headers, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    table = soup.find("table", {"id": "table-currencies"}) or soup.find("table")
    if table is None:
        return []

    # Header
    thead = table.find("thead")
    headers_row = [th.get_text(strip=True) for th in thead.find_all(["th", "td"])] if thead else []

    date_col_idx = 0
    value_col_idx = 1
    for i, h in enumerate(headers_row):
        hu = h.upper()
        if "DATA" in hu or "DATE" in hu:
            date_col_idx = i
        if currency_code.upper() in hu:
            value_col_idx = i

    tbody = table.find("tbody") or table
    records: list[dict] = []
    for row in tbody.find_all("tr"):
        cells = row.find_all(["td", "th"])
        if len(cells) < max(date_col_idx, value_col_idx) + 1:
            continue
        parsed_date = _parse_date(cells[date_col_idx].get_text(strip=True))
        parsed_value = _parse_value(cells[value_col_idx].get_text(strip=True))
        if parsed_date and parsed_value and parsed_value > 0:
            records.append({
                "date": parsed_date,
                "value_100": parsed_value,
                "value_unit": round(parsed_value / MULTIPLIER, 8),
            })
    return records
