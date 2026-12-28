"""
Train the SIP buy-date regressor  (sip_buy_date_model.joblib).

For each historical month the model learns which intra-month day (1–15)
would have given the *best NAV relative advantage* over the baseline day 5
purchase.  Target variable: normalised NAV advantage = (nav_day5 / nav_dayX) - 1
(positive means buying on dayX gave more units than buying on day 5).

Features match EXPECTED_FEATURES in app/services/sip_date_recommender.py exactly:
  candidate_day, month_number, days_in_month, return_5d, return_20d,
  return_60d, volatility_20d, volatility_60d, nav_vs_ma20, nav_vs_ma60,
  history_years

Run from backend/:
    venv/Scripts/python.exe scripts/train_sip_date_model.py
"""
import sys
import asyncio
from pathlib import Path

import httpx
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import cross_val_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "app" / "ml" / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "sip_buy_date_model.joblib"
ALSO_SAVE_ROOT = Path(__file__).resolve().parent.parent.parent / "sip_buy_date_model.joblib"

MFAPI_BASE = "https://api.mfapi.in/mf"
CANDIDATE_DAYS = list(range(1, 16))
BASELINE_DAY = 5
MIN_HISTORY = 252

EXPECTED_FEATURES = [
    "candidate_day", "month_number", "days_in_month", "return_5d", "return_20d",
    "return_60d", "volatility_20d", "volatility_60d", "nav_vs_ma20", "nav_vs_ma60",
    "history_years",
]

# A representative set of diversified direct-growth equity scheme codes
# (large-cap / flexi-cap / mid-cap — the same universe the model is meant to serve)
SCHEME_CODES = [
    119597,  # Parag Parikh Flexi Cap Fund - Direct Growth
    120503,  # Mirae Asset Large Cap Fund - Direct Growth
    125497,  # Axis Bluechip Fund - Direct Growth
    118989,  # HDFC Mid-Cap Opportunities Fund - Direct Growth
    120465,  # DSP Midcap Fund - Direct Growth
    125354,  # Kotak Emerging Equity Fund - Direct Growth
    118778,  # ICICI Prudential Bluechip Fund - Direct Growth
    118701,  # SBI Bluechip Fund - Direct Growth
    120594,  # Nippon India Large Cap Fund - Direct Growth
    118825,  # Franklin India Flexi Cap Fund - Direct Growth
    120716,  # Canara Robeco Equity Diversified Fund - Direct Growth
    118272,  # UTI Flexi Cap Fund - Direct Growth
    119775,  # Motilal Oswal Midcap Fund - Direct Growth
    120505,  # Mirae Asset Emerging Bluechip Fund - Direct Growth
    120847,  # Axis Midcap Fund - Direct Growth
]


async def fetch_nav(scheme_code: int) -> tuple[int, pd.Series | None]:
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{MFAPI_BASE}/{scheme_code}")
            r.raise_for_status()
            payload = r.json()
        rows = payload.get("data") or []
        if not rows:
            return scheme_code, None
        df = pd.DataFrame(rows)
        df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
        df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
        df = df.dropna().loc[df["nav"] > 0].drop_duplicates("date", keep="last").sort_values("date")
        series = df.set_index("date")["nav"].astype("float64")
        return scheme_code, series
    except Exception as exc:
        print(f"  [skip] {scheme_code}: {exc}")
        return scheme_code, None


def build_rows_for_scheme(nav: pd.Series, scheme_code: int) -> list[dict]:
    rows = []
    prices = nav.to_numpy(dtype=np.float64)
    if len(prices) < MIN_HISTORY + 61:
        return rows

    # Iterate month-by-month starting after MIN_HISTORY warm-up
    months = pd.PeriodIndex(nav.index, freq="M").unique()
    for month in months:
        month_start = month.start_time
        month_end = month.end_time
        prior = nav.loc[nav.index < month_start]
        if len(prior) < MIN_HISTORY:
            continue

        # NAVs within the month (for targets)
        month_navs = nav.loc[(nav.index >= month_start) & (nav.index <= month_end)]
        if month_navs.empty:
            continue

        prior_prices = prior.to_numpy(dtype=np.float64)
        daily_ret = prior.pct_change().to_numpy(dtype=np.float64)
        if len(prior_prices) < 61:
            continue
        r20, r60 = daily_ret[-20:], daily_ret[-60:]
        if not (np.isfinite(r20).all() and np.isfinite(r60).all()):
            continue
        prior_nav_val = float(prior_prices[-1])
        ma20 = float(np.mean(prior_prices[-20:]))
        ma60 = float(np.mean(prior_prices[-60:]))
        if ma20 <= 0 or ma60 <= 0:
            continue
        if len(prior_prices) < 6 or len(prior_prices) < 21 or len(prior_prices) < 61:
            continue

        # Find NAV on/after day 5 (baseline)
        baseline_candidates = month_navs[month_navs.index.day >= BASELINE_DAY]
        if baseline_candidates.empty:
            continue
        baseline_nav = float(baseline_candidates.iloc[0])

        base_features = {
            "month_number": int(month.month),
            "days_in_month": int(month.days_in_month),
            "return_5d": prior_nav_val / float(prior_prices[-6]) - 1.0,
            "return_20d": prior_nav_val / float(prior_prices[-21]) - 1.0,
            "return_60d": prior_nav_val / float(prior_prices[-61]) - 1.0,
            "volatility_20d": float(np.std(r20, ddof=1)),
            "volatility_60d": float(np.std(r60, ddof=1)),
            "nav_vs_ma20": prior_nav_val / ma20 - 1.0,
            "nav_vs_ma60": prior_nav_val / ma60 - 1.0,
            "history_years": float((prior.index[-1] - prior.index[0]).days / 365.25),
        }

        for day in CANDIDATE_DAYS:
            day_candidates = month_navs[month_navs.index.day >= day]
            if day_candidates.empty:
                continue
            day_nav = float(day_candidates.iloc[0])
            # Target: relative advantage of buying on this day vs baseline day
            # Positive = more units acquired (lower NAV = better entry)
            target = baseline_nav / day_nav - 1.0
            rows.append({**base_features, "candidate_day": day, "target": target})

    return rows


async def main():
    print(f"Fetching NAV history for {len(SCHEME_CODES)} schemes...")
    tasks = [fetch_nav(code) for code in SCHEME_CODES]
    results = await asyncio.gather(*tasks)

    all_rows = []
    for scheme_code, nav in results:
        if nav is None:
            continue
        scheme_rows = build_rows_for_scheme(nav, scheme_code)
        print(f"  scheme {scheme_code}: {len(scheme_rows)} training rows")
        all_rows.extend(scheme_rows)

    if len(all_rows) < 200:
        print(f"ERROR: Only {len(all_rows)} rows collected — not enough to train. Check network.")
        sys.exit(1)

    df = pd.DataFrame(all_rows)
    df = df.dropna(subset=EXPECTED_FEATURES + ["target"])
    print(f"\nTotal training rows: {len(df)}")

    X = df[EXPECTED_FEATURES].to_numpy(dtype=np.float64)
    y = df["target"].to_numpy(dtype=np.float64)

    model = GradientBoostingRegressor(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        min_samples_leaf=10,
        random_state=42,
    )
    cv_scores = cross_val_score(model, X, y, cv=5, scoring="r2")
    print(f"CV R² scores: {cv_scores.round(4)}  mean={cv_scores.mean():.4f}")

    model.fit(X, y)

    # Wrap in the dict format expected by app/services/sip_date_recommender.py
    artifact = {
        "feature_names": EXPECTED_FEATURES,
        "model": model,
    }

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_PATH)
    print(f"\nSaved model -> {MODEL_PATH}")

    # Also save to project root (legacy path)
    joblib.dump(artifact, ALSO_SAVE_ROOT)
    print(f"Saved model -> {ALSO_SAVE_ROOT}")


if __name__ == "__main__":
    asyncio.run(main())
