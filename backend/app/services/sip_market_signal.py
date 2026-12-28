"""
Live market-regime signal for the Smart SIP Optimization feature.

Loads the classifier trained by scripts/train_sip_regime_model.py and
scores it against the most recent Nifty 50 price history to produce a
regime (Overvalued / Fair / Undervalued) and the equity-allocation
multiplier that regime maps to. See app/ml/regime_features.py for the
feature definitions shared with training, and README.md's "Smart SIP"
section for the full explanation.

The signal is TTL-cached for SIGNAL_CACHE_TTL_SECONDS (default: 15 min)
so that repeated page loads don't hammer yfinance, but users still get
fresh data on each cache expiry.
"""
import asyncio
import json
import time
from functools import lru_cache
from pathlib import Path
from typing import Optional

import joblib
import pandas as pd
import yfinance as yf

from app.ml.regime_features import (
    FEATURE_COLUMNS,
    INDEX_TICKER,
    REGIME_TO_EQUITY_MULTIPLIER,
    latest_feature_row,
)

# Refresh the live price+signal at most once every 15 minutes
SIGNAL_CACHE_TTL_SECONDS = 15 * 60

# In-memory TTL cache — (result_dict, fetched_at_epoch)
_signal_cache: tuple[Optional[dict], float] = (None, 0.0)

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "sip_regime_model.joblib"
METADATA_PATH = ARTIFACT_DIR / "sip_regime_model_metadata.json"

_EXPLANATIONS = {
    "Undervalued": (
        "The market is trading well below its 200-day trend with elevated "
        "volatility/drawdown — historically a favorable window to buy more units."
    ),
    "Fair": "The market is trading close to its longer-term trend — no strong tilt either way.",
    "Overvalued": (
        "The market is trading above its recent trend with low volatility/drawdown — "
        "historically followed by weaker forward returns, so this SIP leans toward "
        "parking more in a liquid/debt fund."
    ),
}


@lru_cache(maxsize=1)
def _load_model():
    if not MODEL_PATH.exists():
        return None, None
    model = joblib.load(MODEL_PATH)
    metadata = json.loads(METADATA_PATH.read_text())
    return model, metadata


def _fetch_recent_history_sync():
    # ~2y of history is comfortably enough warmup for a 252-day rolling window.
    raw = yf.download(INDEX_TICKER, period="2y", progress=False, auto_adjust=True)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return raw[["Close"]].dropna()


async def get_market_signal(force_refresh: bool = False) -> Optional[dict]:
    """
    Returns the current regime signal, or None if the model artifact
    hasn't been trained yet (run scripts/train_sip_regime_model.py) or
    live price history couldn't be fetched.

    Results are cached for SIGNAL_CACHE_TTL_SECONDS to avoid hammering
    the yfinance API on every request. Pass force_refresh=True to bypass.
    """
    global _signal_cache

    now = time.time()
    cached_result, fetched_at = _signal_cache
    if not force_refresh and cached_result is not None and (now - fetched_at) < SIGNAL_CACHE_TTL_SECONDS:
        # Return a copy with updated cache metadata so the frontend knows
        # how stale the data is.
        result = dict(cached_result)
        result["cache_age_seconds"] = int(now - fetched_at)
        result["next_refresh_in_seconds"] = max(0, int(SIGNAL_CACHE_TTL_SECONDS - (now - fetched_at)))
        result["from_cache"] = True
        return result

    try:
        model, metadata = _load_model()
    except Exception:
        # Market data is an optional enhancement; a missing/corrupt artifact
        # must not prevent the baseline SIP allocation from being generated.
        return None
    if model is None:
        return None

    loop = asyncio.get_event_loop()
    try:
        price_df = await loop.run_in_executor(None, _fetch_recent_history_sync)
        signal_inputs = latest_feature_row(price_df)
    except Exception:
        return None

    features_row = [[signal_inputs.features[col] for col in FEATURE_COLUMNS]]
    try:
        regime = model.predict(features_row)[0]
        proba = dict(zip(model.classes_, model.predict_proba(features_row)[0].round(3).tolist()))
    except Exception:
        return None
    multiplier = REGIME_TO_EQUITY_MULTIPLIER.get(regime, 1.0)

    fetched_at = time.time()
    fresh = {
        "regime": regime,
        "confidence": proba.get(regime, None),
        "class_probabilities": proba,
        "equity_multiplier": multiplier,
        "explanation": _EXPLANATIONS.get(regime, ""),
        "as_of": signal_inputs.as_of,
        "index_close": round(signal_inputs.close, 2),
        "indicators": {k: round(v, 2) for k, v in signal_inputs.features.items()},
        "model_name": metadata.get("model_name"),
        "holdout_macro_f1": metadata.get("holdout_macro_f1"),
        "fetched_at_epoch": fetched_at,
    }
    _signal_cache = (fresh, fetched_at)

    result = dict(fresh)
    result["cache_age_seconds"] = 0
    result["next_refresh_in_seconds"] = SIGNAL_CACHE_TTL_SECONDS
    result["from_cache"] = False
    return result
