# Diversifi — AI-Powered Portfolio Diversification & Smart SIP Optimization Platform

A full-stack platform for Indian investors to track portfolios, get a
diversification score with concentration warnings, and generate a
risk-adjusted SIP (Systematic Investment Plan) allocation with growth
projections.

**Stack:** FastAPI (Python) · MongoDB · React (Vite) + Tailwind + Recharts

**ML status:** the diversification engine now has two layers —
1. a rule-based score from declared sector/asset-class labels (`diversification.py`), and
2. an ML layer (`ml_diversification.py`) that clusters holdings by actual
   price correlation and flags "hidden overlap" between holdings that look
   diversified on paper but move together in the market. See "The ML layer,
   explained" below.

The SIP-allocation logic is still rule-based — see "What's next" at the
bottom for the planned PyPortfolioOpt upgrade.

---

## Project structure

```
portfolio-platform/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app, CORS, router wiring
│   │   ├── core/
│   │   │   ├── config.py          # env-based settings
│   │   │   └── security.py        # password hashing + JWT
│   │   ├── db/mongodb.py          # Motor async MongoDB connection
│   │   ├── models/                # Mongo document shape helpers
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── services/
│   │   │   ├── market_data.py        # yfinance price + historical-returns fetching (NSE)
│   │   │   ├── diversification.py    # rule-based diversification scoring (sector/asset-class labels)
│   │   │   ├── ml_diversification.py # ML: correlation clustering + hidden-overlap detection
│   │   │   └── sip_optimizer.py      # rule-based SIP allocation engine
│   │   └── api/routes/            # auth, portfolios, sip, diversification, market
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── pages/                 # Login, Signup, Dashboard, Portfolios, PortfolioDetail, SipPlanner
    │   ├── components/            # AppShell (sidebar), ProtectedRoute
    │   ├── context/AuthContext.jsx
    │   └── lib/api.js             # axios client with JWT interceptor
    └── .env.example
```

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB running locally (or a MongoDB Atlas connection string)

### Installing MongoDB locally (if you don't have it)

- **Mac:** `brew tap mongodb/brew && brew install mongodb-community && brew services start mongodb-community`
- **Windows/Linux:** follow https://www.mongodb.com/docs/manual/installation/
- Or skip local install entirely and use a free [MongoDB Atlas](https://www.mongodb.com/atlas) cluster — just paste its connection string into `MONGO_URI` in the backend `.env`.

---

## 1. Backend setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # edit if your Mongo URI/secret differ
```

Edit `.env`:
```
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=portfolio_platform
JWT_SECRET_KEY=<generate a long random string>
FRONTEND_ORIGIN=http://localhost:5173
```

Run the API:
```bash
uvicorn app.main:app --reload --port 8000
```

- API docs (Swagger UI): http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

> **Note on live prices:** the backend fetches NSE stock prices via
> `yfinance` (Yahoo Finance), which requires normal internet access. If a
> ticker can't be found or Yahoo rate-limits you, the app falls back to
> valuing the holding at your buy price rather than crashing. Mutual fund
> NAV coverage on Yahoo is patchy — see "Known limitations" below.

---

## 2. Frontend setup

```bash
cd frontend
npm install
cp .env.example .env            # points to http://localhost:8000 by default
npm run dev
```

Open http://localhost:5173 — sign up, then start adding portfolios/holdings.

---

## Using the app

1. **Sign up** — you'll set an age, monthly income, and risk appetite (low/moderate/high). Risk appetite drives the SIP allocation engine.
2. **Portfolios → New portfolio** — give it a name (e.g. "Long-term Equity").
3. **Add holding** — enter an NSE ticker (e.g. `TCS`, `RELIANCE`, `INFY` — no need to add `.NS`, the backend adds it), asset type, sector, quantity, and your average buy price. The backend fetches the live price and computes returns.
4. **Diversification score** on the portfolio page shows a 0–100 score plus concentration warnings (e.g. "IT makes up 50% of your portfolio").
5. **SIP Planner** — enter a monthly amount and duration; you'll get a suggested split across Large/Mid/Small Cap, Debt, Gold, and International allocations, plus a projected corpus using the standard SIP future-value formula. The date recommender searches mutual fund schemes and scores dates 1–15 for a selected month with the bundled `sip_buy_date_model.joblib` artifact. It works for any scheme with at least 61 prior NAV observations and a recent NAV (schemes whose latest NAV is more than 45 days old are rejected). The model was trained mainly on diversified direct-growth equity schemes, so the response flags out-of-scope schemes and histories shorter than a year with caveats instead of refusing them. Its relative advantage is a model prediction versus the fixed 5th, not a realized result or backtest; the submitted SIP amount is displayed but was not a trained feature.

   Date recommendation endpoints (authenticated): `GET /api/sip/date-schemes?q=...` searches schemes and `POST /api/sip/date-recommendation` accepts `{ "scheme_code": 125497, "monthly_amount": 5000, "investment_month": "2026-10" }`. Features are computed using NAVs strictly before the requested month.

---

## Known limitations (by design, for this phase)

- **Mutual fund prices:** `yfinance` doesn't reliably cover Indian mutual fund NAVs. For MF holdings, consider swapping `market_data.py`'s price source for the [AMFI NAV API](https://www.amfiindia.com/spages/NAVAll.txt) — the function signature (`get_current_price(ticker)`) is already isolated so this is a contained change.
- **Diversification & SIP logic are rule-based**, not ML — see below for the upgrade path.
- **No password reset / email verification** — out of scope for this phase.
- **Single currency (INR) and single market (NSE/BSE)** by design, per your requirements.

---

## The ML layer, explained

`GET /api/diversification/{portfolio_id}/clusters` runs the correlation
clustering model:

1. **Fetch history** — a year of daily price returns for every priceable
   holding (equity/ETF/mutual fund) via `market_data.get_historical_returns`.
2. **Correlate** — computes the pairwise return-correlation matrix.
3. **Cluster** — runs hierarchical (agglomerative) clustering on a
   correlation-based distance (`1 - correlation`), using a *distance
   threshold* rather than a fixed cluster count, so the number of
   "behavioral" clusters is discovered from the data rather than guessed.
4. **Score & flag** — computes an "effective diversification score" from
   how concentrated your portfolio *value* is across these behavioral
   clusters (not sector labels), and separately flags **hidden overlap**:
   pairs of holdings with *different* declared sectors but correlation
   ≥ 0.7 — i.e. they move together far more than their labels suggest.

The clustering math (`_cluster_from_returns`) is deliberately separated
from the network-fetching step (`analyze_correlation_clusters`) in
`ml_diversification.py`, so it can be — and was — unit-tested with
synthetic correlated return series independent of live market access.
That test confirmed: two stocks driven by the same synthetic "factor" but
labeled with different sectors were correctly clustered together and
flagged as hidden overlap, while an uncorrelated third stock was correctly
identified as its own diversifying cluster.

The frontend shows this on each portfolio's detail page as a "Behavioral
diversification (ML)" section: an effective score (compared against the
label-based score), a cluster breakdown, and any hidden-overlap warnings.

**Tuning knobs**, both in `ml_diversification.py`:
- `CORRELATION_DISTANCE_THRESHOLD` (default 0.45) — lower this to demand
  tighter co-movement before grouping two holdings into one cluster.
- `HIDDEN_OVERLAP_CORRELATION_THRESHOLD` (default 0.7) — the correlation
  bar for flagging a cross-sector pair as a warning.

## What's next

- **SIP optimizer upgrade:** replace the fixed risk-profile percentage
  tables in `sip_optimizer.py` with **PyPortfolioOpt**'s efficient frontier
  / max-Sharpe optimization over historical returns of actual fund/stock
  categories (already installed in `requirements.txt`, not yet wired up).
- **Return prediction:** optionally feed the optimizer model-estimated
  expected returns (e.g. a simple regression or gradient-boosting model on
  historical NAV data) instead of the static
  `CATEGORY_RETURN_ASSUMPTIONS` table.
- **Mutual fund NAVs:** swap `market_data.py`'s price source for the AMFI
  NAV API for better MF coverage (see "Known limitations" above).

Let me know when you're ready to tackle the SIP optimizer upgrade.
