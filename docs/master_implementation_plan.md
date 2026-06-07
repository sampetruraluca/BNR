# Plan Master de Implementare – Prognoză Curs Valutar KRW/RON (BNR)

> **Proiect**: Master – Prognoză Curs Valutar  
> **Monedă**: KRW (100 Woni sud-coreeni) / RON  
> **Sursă date**: Banca Națională a României (BNR) – cursbnr.ro  
> **Data planului**: 2026-06-06  

---

## 1. Rezumat executiv

Aplicația este un sistem end-to-end de prognoză a cursului valutar care acoperă întregul lanț: **colectare date → stocare → preprocesare → antrenare modele → evaluare → selecție câștigător → generare prognoze → vizualizare interactivă → chatbot cu tool calling**. Arhitectura aleasă este un **backend Python (FastAPI) + frontend HTML/JS/CSS** cu o bază de date SQLite locală, fără dependențe de cloud sau servicii externe (excepție: API Gemini pentru chatbot).

---

## 2. Analiza documentelor existente

### 2.1 Fișiere identificate în `docs/`

| Fișier | Rol | Stare |
|---|---|---|
| `instructiuni_initiale.md` | Prima instrucțiune de scraping (POST la cursbnr.ro, USD, beautifulsoup4) | Punct de plecare – conține parametri de bază |
| `PLAN_ANTRENARE_MODELE.md` | Plan detaliat: Prophet + XGBoost + ARIMA/SARIMA, test split 14 zile, MAE/RMSE/MAPE, Plotly | Document principal de referință |
| `instructiuni_antrenare_modele.md` | Instrucțiuni mai vechi: ARIMA + SARIMAX + Exponential Smoothing, TimeSeriesCV, MAE | Versiune anterioară – parțial contradictorie |
| `instructiuni_chatbot.md` | Chatbot pe API localhost:7772, tool calling, widget în frontend dreapta-jos | Arhitectura chatbot-ului |
| `model_utils.py` | Cod Python complet pentru agentul Gemini cu tool calling (USD/RON) | **Reutilizabil** – necesită adaptare pentru KRW |

### 2.2 Cod existent reutilizabil (`model_utils.py`)

Fișierul `model_utils.py` este un modul complet și bine structurat care poate fi **reutilizat aproape integral**:

- ✅ `TOOL_REGISTRY` + `TOOLS_SCHEMA` – registrul de tools (adaptat pentru KRW)
- ✅ `execute_tool_call()` – executorul agentic (reutilizat 100%)
- ✅ `run_bnr_agent()` – loop-ul ReAct cu Gemini (reutilizat 100%)
- ✅ Funcțiile `get_latest_exchange_rate()`, `get_forecast_summary()`, `get_model_metrics()`, `trigger_scrape()` – logica de apel HTTP (adaptată pentru KRW)
- ⚠️ Toate referințele la `"USD/RON"` trebuie schimbate în `"KRW/RON"` (100 woni)

---

## 3. Contradicții identificate între documente

> [!WARNING]
> **Contradicție majoră: Setul de modele ML**

| Document | Modele propuse |
|---|---|
| `PLAN_ANTRENARE_MODELE.md` | **Prophet** + **XGBoost** + **ARIMA/SARIMA** |
| `instructiuni_antrenare_modele.md` | **ARIMA** + **SARIMAX** + **Exponential Smoothing** |

**Recomandare**: Se adoptă setul din `PLAN_ANTRENARE_MODELE.md` (Prophet + XGBoost + ARIMA) ca versiune mai recentă și mai diversă tehnologic. Exponential Smoothing poate fi adăugat ca al 4-lea model opțional.

> [!WARNING]
> **Contradicție: Moneda țintă**

| Document | Monedă |
|---|---|
| `instructiuni_initiale.md` | USD |
| `instructiuni_antrenare_modele.md` | USD/RON |
| `model_utils.py` | USD/RON (hardcodat în toate string-urile și în `trigger_scrape`) |
| **Cerința utilizatorului** | **KRW (100 Woni sud-coreeni)** |

**Recomandare**: Moneda corectă este **KRW** conform cererii explicite a utilizatorului. Toate referințele din cod la "USD" vor fi modificate.

> [!WARNING]
> **Contradicție: Multiplier KRW**

BNR publică cursul KRW pentru **100 unități** (nu 1 unitate). Niciun document existent nu menționează această particularitate. Toate calcule de evaluare (MAE, RMSE, MAPE), afișarea valorilor și prognozele trebuie să țină cont că valoarea din CSV reprezintă prețul RON pentru **100 KRW**, nu pentru 1 KRW.

> [!NOTE]
> **Neclaritate: Numărul de zile de prognoză forward**

`PLAN_ANTRENARE_MODELE.md` menționează prognoze retroactive pe 14 zile (test set). `instructiuni_antrenare_modele.md` menționează „prognoză retroactivă pe 2 săptămâni" și „istoric pe 2 luni". Nu este clar câte zile **în viitor** (Z+1, Z+7, Z+14?) trebuie prognozate. **Planul curent adoptă Z+1 (one-step-ahead) cu posibilitate de extensie la Z+7.**

> [!NOTE]
> **Neclaritate: Metoda de cross-validare**

`instructiuni_antrenare_modele.md` cere `TimeSeriesCrossValidation` pentru tuning hiperparametri. `PLAN_ANTRENARE_MODELE.md` nu menționează CV, ci doar un simplu train/test split. **Planul curent adoptă TimeSeriesCV pentru tuning (walk-forward validation) + test fix pe ultimele 14 zile.**

---

## 4. Arhitectura completă a aplicației

```
┌─────────────────────────────────────────────────────────────────┐
│                        BROWSER / CLIENT                         │
│  ┌──────────────────────────────────┐  ┌────────────────────┐  │
│  │      Dashboard (HTML/JS/CSS)     │  │  Chat Widget (JS)  │  │
│  │  - Grafice Plotly interactive    │  │  - Dreapta-jos     │  │
│  │  - Tabel metrici modele          │  │  - Tool calling    │  │
│  │  - Buton Scrape / Train          │  │  - Gemini API      │  │
│  └──────────────────────────────────┘  └────────────────────┘  │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP (localhost:7772)
┌──────────────────────────▼──────────────────────────────────────┐
│                     BACKEND (FastAPI)                           │
│  ┌────────────┐  ┌────────────┐  ┌───────────┐  ┌──────────┐  │
│  │ /api/scrape│  │ /api/train │  │ /api/rates│  │/api/chat │  │
│  │  POST      │  │  POST      │  │  GET      │  │  POST    │  │
│  └─────┬──────┘  └─────┬──────┘  └─────┬─────┘  └────┬─────┘  │
│        │               │               │              │        │
│  ┌─────▼──────┐  ┌─────▼──────┐  ┌────▼──────┐  ┌────▼─────┐  │
│  │  Scraper   │  │  Trainer   │  │  DB Layer │  │  Agent   │  │
│  │ (requests  │  │ (Prophet + │  │ (SQLite + │  │ (Gemini  │  │
│  │  + BS4)    │  │  XGBoost + │  │ SQLAlchemy│  │  + Tools)│  │
│  └─────┬──────┘  │  ARIMA)    │  └─────┬─────┘  └──────────┘  │
│        │         └─────┬──────┘        │                       │
│        └───────────────┴───────────────┘                       │
│                         │                                       │
│                  ┌──────▼──────┐                               │
│                  │  SQLite DB  │                               │
│                  │ (data.db)   │                               │
│                  └─────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
                           │
                    ┌──────▼──────┐
                    │  CSV Files  │
                    │ (backup /   │
                    │  export)    │
                    └─────────────┘
```

---

## 5. Structura repository-ului

```
BNR/
├── docs/                              # Documentație (existentă)
│   ├── master_implementation_plan.md  # Acest fișier
│   ├── PLAN_ANTRENARE_MODELE.md
│   ├── instructiuni_initiale.md
│   ├── instructiuni_antrenare_modele.md
│   ├── instructiuni_chatbot.md
│   └── model_utils.py                 # Cod prototip chatbot
│
├── backend/                           # [NOU] Server FastAPI
│   ├── main.py                        # Entry point, CORS, router mounting
│   ├── config.py                      # Constante (PORT, DB_PATH, CURRENCY etc.)
│   ├── database.py                    # SQLAlchemy setup, modele ORM, sesiune
│   ├── scraper.py                     # Logica de scraping cursbnr.ro (KRW)
│   ├── trainer.py                     # Antrenare Prophet + XGBoost + ARIMA
│   ├── evaluator.py                   # Calcul MAE, RMSE, MAPE + selecție câștigător
│   ├── forecaster.py                  # Generare prognoze cu modelul câștigător
│   ├── agent.py                       # Agentul Gemini + tool calling (din model_utils.py)
│   └── routers/
│       ├── rates.py                   # GET /api/rates
│       ├── scrape.py                  # POST /api/scrape
│       ├── train.py                   # POST /api/train
│       ├── runs.py                    # GET /api/runs
│       ├── forecast.py                # GET /api/forecast/latest
│       └── chat.py                    # POST /api/chat
│
├── frontend/                          # [NOU] UI static
│   ├── index.html                     # Pagina principală
│   ├── style.css                      # Stiluri globale (dark mode, glassmorphism)
│   └── app.js                         # Logica JS: fetch API, Plotly, chat widget
│
├── models/                            # [NOU] Modele antrenate serializate
│   ├── prophet_model.pkl
│   ├── xgboost_model.pkl
│   └── arima_model.pkl
│
├── data/                              # [NOU] Date CSV (backup / export)
│   └── krw_ron_rates.csv
│
├── data.db                            # [NOU] Baza de date SQLite
├── requirements.txt                   # [NOU] Dependențe Python
├── .env.example                       # [NOU] Template variabile de mediu
└── README.md                          # [NOU] Documentație proiect
```

---

## 6. Tehnologii propuse

### 6.1 Backend

| Component | Tehnologie | Justificare |
|---|---|---|
| Web framework | **FastAPI** | Async, performant, documentare OpenAPI automată, ideal pentru ML |
| Bază de date | **SQLite** + **SQLAlchemy ORM** | Zero configurare, portabil, suficient pentru volume academice |
| Scraping | **requests** + **BeautifulSoup4** | Specificat explicit în `instructiuni_initiale.md` |
| Model 1 | **Prophet (Meta)** | Specificat în `PLAN_ANTRENARE_MODELE.md`; robust la date lipsă (weekend/sărbători) |
| Model 2 | **XGBoost** | Specificat în `PLAN_ANTRENARE_MODELE.md`; necesită feature engineering |
| Model 3 | **ARIMA/SARIMA** (`pmdarima`) | Specificat în ambele documente; `auto_arima` pentru tuning automat |
| Serializare modele | **joblib** + **pickle** | Specificat în `PLAN_ANTRENARE_MODELE.md` |
| Validare cruce | **TimeSeriesSplit** (sklearn) | Specificat în `instructiuni_antrenare_modele.md` |
| LLM / Chatbot | **Gemini 1.5 Flash** (`google-generativeai`) | Specificat în `model_utils.py` existent |
| Variabile mediu | **python-dotenv** | Standard pentru cheile API |

### 6.2 Frontend

| Component | Tehnologie | Justificare |
|---|---|---|
| UI | **HTML5 + Vanilla CSS + JS** | Standard proiect; fără framework suplimentar |
| Grafice | **Plotly.js** (CDN) | Specificat explicit în `PLAN_ANTRENARE_MODELE.md` + `instructiuni_antrenare_modele.md` |
| Chat widget | **JavaScript nativ** | Poziționat dreapta-jos conform `instructiuni_chatbot.md` |
| Design | Dark mode + glassmorphism | Estetic modern, premium |
| Fonturi | **Inter** (Google Fonts) | Lizibilitate maximă pentru date financiare |

### 6.3 Dependențe Python (requirements.txt)

```
fastapi
uvicorn[standard]
sqlalchemy
requests
beautifulsoup4
pandas
numpy
scikit-learn
prophet
xgboost
pmdarima
joblib
plotly
google-generativeai
python-dotenv
```

---

## 7. Fluxul complet al aplicației

### 7.1 Colectare date

```
Utilizator apasă "Actualizează date" (sau chatbot primește cerere)
    │
    ▼
POST /api/scrape { currency_code: "KRW", start_date: "22/02/2020" }
    │
    ▼
scraper.py:
  1. POST la cursbnr.ro/curs-valutar-bnr
     - Payload: currency=KRW, dataStart=22/02/2020
     - Header: User-Agent standard
  2. Parsare HTML: <table id="table-currencies">
     - <thead> → extrage coloanele (Data, KRW)
     - <td> → extrage rândurile
  3. Curățare: conversie date, eliminare duplicates
  4. Stocare în DB (tabel exchange_rates)
  5. Export CSV backup în data/krw_ron_rates.csv
    │
    ▼
Răspuns JSON: { "message": "X rânduri noi importate", "total": N }
```

> [!IMPORTANT]
> **Particularitate KRW**: Valoarea din BNR este pentru 100 KRW, nu 1 KRW. La stocare se salvează valoarea brută (pentru 100 KRW) ȘI valoarea unitară (împărțită la 100). La afișare se va specifica clar unitatea.

### 7.2 Stocare date

**Schema bazei de date SQLite:**

```sql
-- Cursuri brute
CREATE TABLE exchange_rates (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        DATE    UNIQUE NOT NULL,
    currency    TEXT    NOT NULL DEFAULT 'KRW',
    value_100   REAL    NOT NULL,  -- valoarea BNR pentru 100 KRW (ex: 0.3456 RON)
    value_unit  REAL    NOT NULL,  -- valoarea unitară (value_100 / 100)
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Rulări de antrenare
CREATE TABLE training_runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    winner_model TEXT,
    winner_mae   REAL,
    status       TEXT DEFAULT 'running'  -- running / done / error
);

-- Rezultate per model
CREATE TABLE model_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER REFERENCES training_runs(id),
    model_name  TEXT,
    mae         REAL,
    rmse        REAL,
    mape        REAL,
    params      TEXT   -- JSON cu hiperparametrii optimi
);

-- Prognoze
CREATE TABLE forecasts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER REFERENCES training_runs(id),
    model_name      TEXT,
    forecast_date   DATE,
    predicted_value REAL,
    lower_95        REAL,
    upper_95        REAL,
    actual_value    REAL   -- NULL pentru zilele viitoare
);
```

### 7.3 Antrenare modele

```
POST /api/train
    │
    ▼
trainer.py:
  1. Încarcă date din DB (exchange_rates)
  2. Preprocesare:
     - Sortare cronologică
     - Interpolare valori lipsă (weekend/sărbători) – forward fill
     - Feature engineering pentru XGBoost:
       * lag_1, lag_2, lag_3 (cursuri anterioare)
       * rolling_mean_7, rolling_mean_14
       * day_of_week, month
  3. Split: Train = toate datele - ultimele 14 zile
            Test  = ultimele 14 zile
  4. Antrenare cu TimeSeriesSplit (CV) pentru tuning:
     ┌──────────────────────────────────────────┐
     │  Model 1: Prophet                        │
     │   - Sezonalitate săptămânală activată    │
     │   - Fitting pe date cu gap-uri (weekend) │
     │   - Interval de predicție 95%            │
     └──────────────────────────────────────────┘
     ┌──────────────────────────────────────────┐
     │  Model 2: XGBoost Regressor              │
     │   - Input: lag features + date features  │
     │   - Tuning: n_estimators, max_depth, lr  │
     │   - GridSearchCV / TimeSeriesSplit        │
     └──────────────────────────────────────────┘
     ┌──────────────────────────────────────────┐
     │  Model 3: ARIMA (auto_arima)             │
     │   - pmdarima.auto_arima pentru (p,d,q)  │
     │   - Testare SARIMA cu sezonalitate m=5  │
     │   - Intervale de predicție bootstrap     │
     └──────────────────────────────────────────┘
```

### 7.4 Evaluare modele

```
evaluator.py:
  Pentru fiecare model, pe Test Set (14 zile):
    - MAE  = mean(|predicted - actual|)           [în RON, pentru 100 KRW]
    - RMSE = sqrt(mean((predicted - actual)²))
    - MAPE = mean(|predicted - actual| / actual) × 100  [%]
  
  Output: tabel comparativ { model, MAE, RMSE, MAPE }
  Salvare în DB: tabel model_results
```

### 7.5 Selecție model câștigător

```
evaluator.py:
  Criteriu primar:   MAE minim (conform ambelor documente)
  Criteriu secundar: RMSE minim (tie-breaker)
  
  winner_model ← argmin(MAE)
  Salvare în training_runs.winner_model
  Serializare model câștigător:
    - Prophet  → models/prophet_model.pkl  (via joblib)
    - XGBoost  → models/xgboost_model.pkl (via joblib)
    - ARIMA    → models/arima_model.pkl   (via joblib)
```

### 7.6 Generare prognoze

```
GET /api/forecast/latest
    │
    ▼
forecaster.py:
  1. Încarcă modelul câștigător din models/
  2. Generează prognoze pentru Z+1 (ziua următoare)
     - Opțional: Z+2 ... Z+7 (orizont extins)
  3. Calculează intervale de predicție 95%
  4. Salvează în tabel forecasts
  5. Returnează JSON cu valorile prognozate + CI
```

### 7.7 Afișare grafice (Plotly)

**Grafice implementate în frontend (Plotly.js):**

1. **Graficul principal** (istoric + prognoză):
   - Linie albastră: cursul oficial KRW/RON (100 KRW) pe ultimele 2 luni
   - Linie portocalie: prognoza retroactivă pe 14 zile (test set)
   - Bandă shaded: interval de predicție 95%
   - Marker special: prognoza Z+1

2. **Tabel comparativ modele**:
   - Rânduri: Prophet, XGBoost, ARIMA
   - Coloane: MAE, RMSE, MAPE%, câștigător (highlight)

3. **Grafice diagnostice**:
   - Histograma reziduurilor (erori pe test set, per model)
   - Curba evoluției erorii zi cu zi pe test set

### 7.8 Integrare chatbot

```
Chat Widget (frontend, dreapta-jos):
  - Buton flotant → expandare panel
  - Input text + buton Send
  - Afișare conversație cu bule (user / bot)
  
POST /api/chat { "message": "Care e cursul KRW de azi?" }
    │
    ▼
chat.py (router) → agent.py:
  1. Primește mesajul utilizatorului
  2. Inițializează/continuă sesiunea chat cu Gemini 1.5 Flash
  3. Modelul decide dacă apelează un tool sau răspunde direct
```

### 7.9 Tool Calling (Chatbot ↔ API)

```
Tool Registry (din model_utils.py adaptat):

┌─────────────────────────────────────────────────────────────┐
│  Tool: get_latest_exchange_rate                             │
│  Trigger: "Care e cursul KRW azi?" / "cursul actual"        │
│  Apel intern: GET /api/rates → ultimul rând                 │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│  Tool: get_forecast_summary                                 │
│  Trigger: "prognoza" / "predicție" / "mâine"                │
│  Apel intern: GET /api/forecast/latest                      │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│  Tool: get_model_metrics                                    │
│  Trigger: "compară modele" / "MAE" / "acuratețe"            │
│  Apel intern: GET /api/runs?limit=1                         │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│  Tool: trigger_scrape                                       │
│  Trigger: "actualizează" / "date noi" / "BNR"              │
│  Apel intern: POST /api/scrape { currency: "KRW" }          │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│  Tool: trigger_training [NOU față de model_utils.py]        │
│  Trigger: "antrenează" / "reantrenează" / "train"           │
│  Apel intern: POST /api/train                               │
└─────────────────────────────────────────────────────────────┘

Flux ReAct (din model_utils.py – reutilizat):
  User Message → Gemini → FunctionCall? 
    DA  → execute_tool_call() → FunctionResponse → Gemini → repetă
    NU  → text final → frontend
  MAX_ITERATIONS = 5 (anti-loop)
```

---

## 8. Riscuri și neclarități

### 8.1 Riscuri tehnice

| Risc | Probabilitate | Impact | Mitigare |
|---|---|---|---|
| Site cursbnr.ro schimbă structura HTML | Medie | Mare | Scraper cu try/except + logging detaliat; test periodic |
| Prophet nu se instalează pe Windows (dependențe C++) | Medie | Mare | Alternativă: `neuralprophet` sau `statsforecast` |
| ARIMA auto_arima durează prea mult (>30 min) | Mică | Medie | Limitare `max_p`, `max_q`; timeout în trainer |
| Date KRW lipsă pentru perioade mari | Medie | Medie | BNR nu publică KRW pentru zilele de weekend – interpolare necesară |
| Cheia GEMINI_API_KEY expirată/lipsă | Mică | Medie | Fallback: chatbot fără tool calling, răspunsuri preset |
| XGBoost overfitting cu lag features | Medie | Medie | Regularizare L1/L2, CV corect temporal |

### 8.2 Neclarități deschise (necesită confirmare)

> [!IMPORTANT]
> **Q1**: Orizontul de prognoză forward: **Z+1 doar** sau **Z+7** (săptămână)?  
> *Planul curent adoptă Z+1 cu afișare de 3-7 zile dacă modelul permite.*

> [!IMPORTANT]
> **Q2**: Aplicația trebuie să ruleze **complet offline** (fără GEMINI_API_KEY) sau cheia este garantat disponibilă?  
> *Planul curent presupune că GEMINI_API_KEY este disponibilă; chatbot-ul devine non-funcțional fără ea.*

> [!IMPORTANT]
> **Q3**: Data de start pentru scraping: **22/02/2020** (din `instructiuni_initiale.md`) sau altă dată?  
> *Planul curent folosește 22/02/2020 ca implicit.*

> [!NOTE]
> **Q4**: Trebuie implementat **re-antrenare automată** (cron job / scheduler) sau doar manuală?  
> *`instructiuni_antrenare_modele.md` menționează „linie automată de reantrenare". Planul curent implementează doar buton manual + opțional scheduler APScheduler.*

> [!NOTE]
> **Q5**: Reantrenarea se face pe **toate datele istorice** sau doar pe **ultimele N luni**?

> [!NOTE]
> **Q6**: Valoarea afișată trebuie să fie pentru **100 KRW** (cum publică BNR) sau pentru **1 KRW** (valoarea unitară)?  
> *Planul curent salvează ambele și afișează valoarea pentru 100 KRW cu mențiunea explicită.*

---

## 9. Plan de implementare – Etape

### Etapa 1: Setup proiect și colectare date
**Durată estimată**: 1-2 zile

- [ ] Crearea structurii de directoare (`backend/`, `frontend/`, `data/`, `models/`)
- [ ] `requirements.txt` cu toate dependențele
- [ ] `.env.example` cu `GEMINI_API_KEY`, `BNR_BACKEND_URL`, `PORT`
- [ ] `backend/config.py` – constante globale (CURRENCY="KRW", MULTIPLIER=100, PORT=7772)
- [ ] `backend/scraper.py` – POST la cursbnr.ro, parsare HTML, extragere date KRW
- [ ] Test manual scraper: verificare că extrage corect coloanele și valorile KRW
- [ ] `data/krw_ron_rates.csv` – export inițial

**Verificare**: Scraperul returnează un DataFrame corect cu coloanele `date`, `value_100`, `value_unit`.

---

### Etapa 2: Baza de date și API de bază
**Durată estimată**: 1 zi

- [ ] `backend/database.py` – SQLAlchemy ORM: modele `ExchangeRate`, `TrainingRun`, `ModelResult`, `Forecast`
- [ ] `backend/main.py` – FastAPI app, CORS, mount routere
- [ ] `backend/routers/rates.py` – `GET /api/rates` (returnează lista cursuri)
- [ ] `backend/routers/scrape.py` – `POST /api/scrape` (declanșează scraperul, salvează în DB)
- [ ] Testare endpoints cu browser / curl

**Verificare**: `GET /api/rates` returnează lista de cursuri JSON corect.

---

### Etapa 3: Antrenare și evaluare modele ML
**Durată estimată**: 2-3 zile

- [ ] `backend/trainer.py` – preprocesare, feature engineering, antrenare Prophet/XGBoost/ARIMA
- [ ] `backend/evaluator.py` – calcul MAE, RMSE, MAPE; selecție câștigător; serializare modele
- [ ] `backend/routers/train.py` – `POST /api/train` (declanșează antrenarea async)
- [ ] `backend/routers/runs.py` – `GET /api/runs` (returnează istoricul rulărilor)
- [ ] Salvare modele în `models/`
- [ ] Test antrenare completă end-to-end

**Verificare**: Toate cele 3 modele se antrenează, metricile sunt calculate, câștigătorul este selectat și salvat.

---

### Etapa 4: Generare prognoze
**Durată estimată**: 1 zi

- [ ] `backend/forecaster.py` – încarcă modelul câștigător, generează Z+1 (+ opțional Z+7)
- [ ] Calculare intervale de predicție 95% pentru fiecare model
- [ ] `backend/routers/forecast.py` – `GET /api/forecast/latest`
- [ ] Salvare prognoze în DB (tabel `forecasts`)

**Verificare**: `GET /api/forecast/latest` returnează prognoza corectă cu CI pentru modelul câștigător.

---

### Etapa 5: Frontend – Dashboard de bază
**Durată estimată**: 1-2 zile

- [ ] `frontend/index.html` – structura paginii: header, grafice, tabel, butoane, chat placeholder
- [ ] `frontend/style.css` – dark mode, glassmorphism, Inter font, animații micro
- [ ] `frontend/app.js` – fetch date de la API, render Plotly grafic principal
- [ ] Graficul Plotly: linie real + linie prognoză + bandă CI 95%
- [ ] Buton "Actualizează date" → `POST /api/scrape`
- [ ] Buton "Antrenează modele" → `POST /api/train`
- [ ] Tabel comparativ modele (MAE, RMSE, MAPE)

**Verificare**: Pagina se deschide la `http://localhost:7772`, graficul se afișează corect.

---

### Etapa 6: Frontend – Grafice diagnostice
**Durată estimată**: 1 zi

- [ ] Histograma reziduurilor (erori pe test set, per model)
- [ ] Curba evoluției erorii zi cu zi pe test set
- [ ] Grafic comparativ: cursul real vs. predicțiile tuturor celor 3 modele simultan
- [ ] Tooltip-uri interactive pe grafice cu valori exacte

**Verificare**: Graficele diagnostice se afișează corect și sunt interactive.

---

### Etapa 7: Chatbot cu Tool Calling
**Durată estimată**: 1-2 zile

- [ ] `backend/agent.py` – adaptat din `docs/model_utils.py`:
  - Schimbare referințe USD → KRW
  - Adăugare tool `trigger_training` (POST /api/train)
  - System prompt adaptat pentru KRW
- [ ] `backend/routers/chat.py` – `POST /api/chat` (primește mesaj, returnează răspuns agent)
- [ ] `frontend/app.js` – widget chat:
  - Buton flotant dreapta-jos
  - Panel expandabil cu bule de conversație
  - Input + Send
  - Afișare status „Agent gândește..." în timp real
- [ ] Test tool calling cu întrebări reale

**Verificare**: Chatbot-ul răspunde corect la „Care e cursul KRW azi?", „Prognoza pentru mâine?", „Compară modelele", „Actualizează datele".

---

### Etapa 8: Polish, documentație și livrare
**Durată estimată**: 1 zi

- [ ] `README.md` – instrucțiuni de instalare și pornire
- [ ] Tratare erori și edge cases (DB goală, modele neantrenate, API Gemini down)
- [ ] Mesaje de stare în UI (loading spinners, toast notifications)
- [ ] Verificare multiplier KRW în toate afișările și calculele
- [ ] Testare completă end-to-end: scrape → train → forecast → chat
- [ ] (Opțional) Scheduler APScheduler pentru re-antrenare zilnică automată

**Verificare finală**: Fluxul complet funcționează de la zero: baza de date goală → scrape → train → forecast → vizualizare → chat.

---

## 10. Diagrama Gantt simplificată

```
Etapa 1: Setup + Scraper       ████████░░░░░░░░░░░░░░░░░░░░░░░░
Etapa 2: DB + API bază         ░░░░████░░░░░░░░░░░░░░░░░░░░░░░░
Etapa 3: Modele ML             ░░░░░░░░████████████░░░░░░░░░░░░
Etapa 4: Prognoze              ░░░░░░░░░░░░░░░░████░░░░░░░░░░░░
Etapa 5: Frontend bază         ░░░░░░░░░░░░░░░░░░░░████████░░░░
Etapa 6: Grafice diagnostice   ░░░░░░░░░░░░░░░░░░░░░░░░████░░░░
Etapa 7: Chatbot               ░░░░░░░░░░░░░░░░░░░░░░░░░░░░████
Etapa 8: Polish + Docs         ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░██
```

---

## 11. Observații finale

1. **`model_utils.py`** din `docs/` este cod de producție bun, **nu un simplu prototip**. Va fi integrat direct în `backend/agent.py` cu modificări minore.
2. **KRW multiplier = 100** este aspectul critic cel mai susceptibil la bug-uri. Trebuie gestionat explicit și consistent în tot codul.
3. **Prophet pe Windows** poate necesita `conda` sau build tools pentru compilarea dependențelor C++. Se va documenta alternativa `statsforecast` ca fallback.
4. **Portul 7772** este fixat în `instructiuni_chatbot.md` – va fi menținut ca default, configurabil prin `.env`.
5. Aplicația este **self-contained** (fără cloud DB, fără Docker obligatoriu) – rulează cu `uvicorn backend.main:app --port 7772`.
