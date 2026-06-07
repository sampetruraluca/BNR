# BNR KRW Forecast 🇰🇷

> **Prognoză curs valutar KRW/RON (100 Woni sud-coreeni)**  
> Date: Banca Națională a României (cursbnr.ro)  
> Modele ML: Prophet · XGBoost · ARIMA  
> Proiect de master

---

## Instalare rapidă

### 1. Cerințe
- Python 3.10+
- pip

### 2. Instalare dependențe

```powershell
pip install -r requirements.txt
```

> **Notă Windows (Prophet)**: Dacă Prophet eșuează la instalare, rulați mai întâi:
> ```
> conda install -c conda-forge prophet
> ```
> sau instalați [Build Tools for Visual Studio](https://visualstudio.microsoft.com/visual-cpp-build-tools/).

### 3. Configurare cheie API Gemini

```powershell
Copy-Item .env.example .env
# Editați .env și adăugați cheia GEMINI_API_KEY
```

Obțineți cheia gratuită de la: https://aistudio.google.com/app/apikey

### 4. Pornire server

```powershell
uvicorn backend.main:app --host 0.0.0.0 --port 7772 --reload
```

### 5. Accesare aplicație

- **Dashboard**: http://localhost:7772
- **API Docs (Swagger)**: http://localhost:7772/docs
- **API Docs (ReDoc)**: http://localhost:7772/redoc

---

## Fluxul de utilizare

```
1. Deschide http://localhost:7772
2. Apasă "Actualizează Date BNR"     → scraping date KRW de la 22/02/2020
3. Apasă "Antrenează Modele ML"       → antrenare Prophet + XGBoost + ARIMA (~5-15 min)
4. Vizualizează graficele și tabelul  → câștigătorul este selectat automat
5. Interacționează cu chatbot-ul      → dreapta jos, întreabă în română
```

---

## Structura proiectului

```
BNR/
├── backend/
│   ├── main.py          # FastAPI entry point (port 7772)
│   ├── config.py        # Constante globale (KRW, multiplier=100)
│   ├── database.py      # SQLAlchemy ORM (SQLite)
│   ├── scraper.py       # Scraping cursbnr.ro
│   ├── trainer.py       # Prophet + XGBoost + ARIMA
│   ├── agent.py         # Gemini tool calling
│   └── routers/         # Endpointuri FastAPI
├── frontend/
│   ├── index.html       # Dashboard
│   ├── style.css        # Dark mode glassmorphism
│   └── app.js           # Plotly charts + chat widget
├── models/              # Modele serializate (joblib)
├── data/                # CSV backup
├── docs/                # Documentație proiect
├── data.db              # SQLite (auto-creat)
├── requirements.txt
└── .env                 # Chei API (nu se commitează)
```

---

## API Endpoints

| Endpoint | Metodă | Descriere |
|---|---|---|
| `/api/rates` | GET | Lista cursuri KRW/RON |
| `/api/scrape` | POST | Actualizare date BNR |
| `/api/train` | POST | Antrenare modele ML |
| `/api/runs` | GET | Istoric rulări antrenare |
| `/api/forecast/latest` | GET | Prognoza modelului câștigător |
| `/api/chat` | POST | Chatbot Gemini |
| `/health` | GET | Status server |

---

## Notă importantă: Multiplier KRW

BNR publică cursul KRW pentru **100 Woni** (nu 1 Won).  
Toate valorile din aplicație sunt exprimate în **RON per 100 KRW**.  
Exemplu: `0.3456 RON` = prețul a 100 Woni sud-coreeni.

---

## Modele ML utilizate

| Model | Avantaje | Hiperparametri |
|---|---|---|
| **Prophet** | Robust la date lipsă (weekend/sărbători), sezonalitate automată | `changepoint_prior_scale`, sezonalitate |
| **XGBoost** | Captează pattern-uri non-liniare din lag features | `n_estimators`, `max_depth`, `learning_rate` |
| **ARIMA** | Standard statistic, autocorelare temporală | Auto-selectat prin `auto_arima` (AIC) |

**Selecție câștigător**: modelul cu MAE minim pe ultimele 14 zile (test set).

---

## Chatbot – Exemple de întrebări

```
"Care este cursul KRW de azi?"
"Care este prognoza pentru mâine?"
"Compară performanța modelelor"
"Actualizează datele de la BNR"
"Antrenează modelele din nou"
"Care model are cea mai mică eroare?"
```
