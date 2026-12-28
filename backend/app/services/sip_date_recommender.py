import re
from datetime import date
from typing import Any

import httpx
import numpy as np
import pandas as pd

MFAPI_BASE_URL = "https://api.mfapi.in/mf"
AMFI_NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
EXPECTED_FEATURES = [
    "candidate_day", "month_number", "days_in_month", "return_5d", "return_20d",
    "return_60d", "volatility_20d", "volatility_60d", "nav_vs_ma20", "nav_vs_ma60",
    "history_years",
]
CANDIDATE_DAYS = list(range(1, 16))
BASELINE_DAY = 5
# The features need 61 NAV points (60-day window plus one). Any scheme with that much
# history can be scored; the model is NAV-only and uses relative features.
MIN_HISTORY = 61
# The model was trained on schemes with at least a year of NAVs. Shorter histories still
# score, but the response carries a caveat.
RECOMMENDED_HISTORY = 252
# Latest NAV must be at most this old relative to the investment month (or today, if the
# month is in the future). Stale series, such as closed or merged schemes, cannot be scored.
MAX_NAV_STALENESS_DAYS = 45
# Used only to flag schemes whose name suggests they differ from the training universe.
# It produces a caveat, never a refusal.
TRAINING_INCLUDE_PATTERN = re.compile(
    r"direct.*growth.*(flexi.?cap|multi.?cap|large.?cap|mid.?cap|small.?cap|"
    r"large and mid cap|focused fund|value fund|contra fund|elss|index fund|equity fund|diversified equity)"
    r"|(flexi.?cap|multi.?cap|large.?cap|mid.?cap|small.?cap|large and mid cap|focused fund|"
    r"value fund|contra fund|elss|index fund|equity fund|diversified equity).*direct.*growth",
    re.IGNORECASE,
)
TRAINING_EXCLUDE_PATTERN = re.compile(
    r"international|overseas|offshore|global|emerging markets|latin america|china|japan|korea|"
    r"equity savings|dividend yield|arbitrage|banking|financial services|pharma|healthcare|"
    r"information technology|\bit\b|defence|defense|energy|infrastructure|real estate|"
    r"consumption|manufacturing|commodit|sectoral|thematic",
    re.IGNORECASE,
)


async def search_schemes(query: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(f"{MFAPI_BASE_URL}/search", params={"q": query})
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, list):
            return []
        return [
            {"scheme_code": int(row["schemeCode"]), "scheme_name": row["schemeName"]}
            for row in data
            if str(row.get("schemeCode", "")).isdigit() and row.get("schemeName")
        ]
    except (httpx.HTTPError, ValueError):
        # MFAPI's search endpoint is occasionally unavailable. AMFI publishes
        # the current scheme master with NAVs, so it can still power lookup;
        # historical NAV scoring continues to use MFAPI in fetch_scheme_history.
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(AMFI_NAV_URL)
            response.raise_for_status()
        needle = query.casefold().strip()
        results = []
        for line in response.text.splitlines():
            fields = line.split(";")
            if len(fields) < 2 or not fields[0].strip().isdigit():
                continue
            name = fields[1].strip()
            if needle in name.casefold():
                results.append({"scheme_code": int(fields[0]), "scheme_name": name})
        return results[:100]


async def fetch_scheme_history(scheme_code: int) -> tuple[str, pd.Series]:
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(f"{MFAPI_BASE_URL}/{scheme_code}")
        response.raise_for_status()
        payload = response.json()
    meta = payload.get("meta") or {}
    rows = payload.get("data") or []
    scheme_name = meta.get("scheme_name")
    if not scheme_name or not rows:
        raise ValueError("No NAV history was returned for this scheme.")
    history = pd.DataFrame(rows)
    history["date"] = pd.to_datetime(history["date"], format="%d-%m-%Y", errors="coerce")
    history["nav"] = pd.to_numeric(history["nav"], errors="coerce")
    history = history.dropna(subset=["date", "nav"])
    history = history.loc[history["nav"] > 0].drop_duplicates("date", keep="last").sort_values("date")
    return scheme_name, history.set_index("date")["nav"].astype("float64")


def is_within_training_scope(scheme_name: str) -> bool:
    return bool(TRAINING_INCLUDE_PATTERN.search(scheme_name)) and not TRAINING_EXCLUDE_PATTERN.search(scheme_name)


def make_candidate_features(nav: pd.Series, investment_month: str) -> tuple[pd.DataFrame, str, int]:
    month = pd.Period(investment_month, freq="M")
    month_start = month.start_time
    # This strict cutoff ensures even a past-month request cannot see that month's NAVs.
    prior = nav.loc[nav.index < month_start].dropna().sort_index()
    if len(prior) < MIN_HISTORY:
        raise ValueError(f"This scheme has fewer than {MIN_HISTORY} NAV observations before {investment_month}.")
    # For a future month, measure staleness from today rather than from that month's start.
    reference = min(month_start, pd.Timestamp.now().normalize())
    if (reference - prior.index[-1]).days > MAX_NAV_STALENESS_DAYS:
        raise ValueError(
            f"The latest NAV for this scheme is from {prior.index[-1].date().isoformat()}, too old to score "
            f"{investment_month}. The scheme may be closed, merged or no longer publishing NAVs."
        )
    prices = prior.to_numpy(dtype=np.float64)
    daily_returns = prior.pct_change().to_numpy(dtype=np.float64)
    if not np.isfinite(prices[-MIN_HISTORY:]).all():
        raise ValueError("The scheme does not have enough clean NAV history to score this month.")
    r20, r60 = daily_returns[-20:], daily_returns[-60:]
    prior_nav = float(prices[-1])
    ma20, ma60 = float(np.mean(prices[-20:])), float(np.mean(prices[-60:]))
    if not np.isfinite(r20).all() or not np.isfinite(r60).all() or ma20 <= 0 or ma60 <= 0:
        raise ValueError("The scheme's NAV history is incomplete for the trained feature set.")
    base = {
        "month_number": int(month.month),
        "days_in_month": int(month.days_in_month),
        "return_5d": prior_nav / float(prices[-6]) - 1.0,
        "return_20d": prior_nav / float(prices[-21]) - 1.0,
        "return_60d": prior_nav / float(prices[-61]) - 1.0,
        "volatility_20d": float(np.std(r20, ddof=1)),
        "volatility_60d": float(np.std(r60, ddof=1)),
        "nav_vs_ma20": prior_nav / ma20 - 1.0,
        "nav_vs_ma60": prior_nav / ma60 - 1.0,
        "history_years": float((prior.index[-1] - prior.index[0]).days / 365.25),
    }
    matrix = pd.DataFrame([{**base, "candidate_day": day} for day in CANDIDATE_DAYS], columns=EXPECTED_FEATURES)
    return matrix, prior.index[-1].date().isoformat(), len(prior)


def build_caveats(within_training_scope: bool, history_obs: int) -> list[str]:
    caveats = []
    if not within_training_scope:
        caveats.append(
            "The model was trained mainly on diversified direct-growth equity schemes. This scheme uses the same "
            "NAV-based inputs, but its score extrapolates beyond that training set, so treat it as indicative."
        )
    if history_obs < RECOMMENDED_HISTORY:
        caveats.append(
            f"Only {history_obs} NAV observations are available (about {history_obs / 252:.1f} years). "
            "The model was trained on schemes with at least a year of history, so this score is less reliable."
        )
    return caveats


async def recommend(model: dict, scheme_code: int, monthly_amount: float, investment_month: str) -> dict:
    feature_names = model.get("feature_names")
    if feature_names != EXPECTED_FEATURES:
        raise RuntimeError("The loaded SIP date model has an unexpected feature contract.")
    scheme_name, nav = await fetch_scheme_history(scheme_code)
    features, as_of, history_obs = make_candidate_features(nav, investment_month)
    within_scope = is_within_training_scope(scheme_name)
    scores = np.asarray(model["model"].predict(features[feature_names].to_numpy()), dtype=float)
    if scores.shape != (len(CANDIDATE_DAYS),) or not np.isfinite(scores).all():
        raise RuntimeError("The SIP date model returned invalid scores.")
    chosen_index = int(np.argmax(scores))
    chosen_day = CANDIDATE_DAYS[chosen_index]
    baseline_score = float(scores[CANDIDATE_DAYS.index(BASELINE_DAY)])
    chosen_score = float(scores[chosen_index])
    ranked_candidates = sorted(
        zip(CANDIDATE_DAYS, scores.tolist()), key=lambda candidate: candidate[1], reverse=True
    )[:5]
    return {
        "scheme_code": scheme_code,
        "scheme_name": scheme_name,
        "investment_month": investment_month,
        "monthly_amount": round(monthly_amount, 2),
        "recommended_day": chosen_day,
        "recommended_date": date.fromisoformat(f"{investment_month}-{chosen_day:02d}").isoformat(),
        "predicted_relative_advantage_pct": round(chosen_score * 100, 4),
        "fixed_day": BASELINE_DAY,
        "fixed_day_predicted_relative_advantage_pct": round(baseline_score * 100, 4),
        "predicted_difference_vs_fixed_day_pct": round((chosen_score - baseline_score) * 100, 4),
        "candidate_dates": [
            {
                "day": day,
                "date": date.fromisoformat(f"{investment_month}-{day:02d}").isoformat(),
                "predicted_relative_advantage_pct": round(float(score) * 100, 4),
                "difference_vs_fixed_day_pct": round((float(score) - baseline_score) * 100, 4),
            }
            for day, score in ranked_candidates
        ],
        "feature_data_as_of": as_of,
        "history_observations": history_obs,
        "within_training_scope": within_scope,
        "caveats": build_caveats(within_scope, history_obs),
        "note": "Model-predicted relative NAV advantage versus the fixed 5th SIP, using the first available NAV on or after each calendar day. This is not a realized return or backtest result; monthly amount is not a trained model feature.",
    }
