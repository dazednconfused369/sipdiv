"""
Shared feature engineering for the SIP market-regime model.

This module is imported by BOTH the offline training script
(scripts/train_sip_regime_model.py) and the live serving path
(app/services/sip_market_signal.py) so the features the model sees at
inference time are computed by the exact same code that built its
training set (no train/serve skew).

All signals are derived purely from price history (no valuation ratios
like P/E, which aren't reliably available historically for the index
via free APIs) — this is a technical/mean-reversion proxy for
"valuation", not a fundamentals-based one.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

INDEX_TICKER = "^NSEI"  # Nifty 50

FEATURE_COLUMNS = [
    "dma200_dist_pct",
    "dma50_dist_pct",
    "rsi_14",
    "vol_21d_annualized_pct",
    "drawdown_from_52w_high_pct",
]

REGIME_CLASSES = ["Overvalued", "Fair", "Undervalued"]

# Equity multiplier applied to the *equity portion* of a user's base SIP
# allocation. 1.0 = no change. >1 tilts more of the fixed monthly budget
# into equity (buy the dip); <1 tilts it toward a liquid/debt park.
REGIME_TO_EQUITY_MULTIPLIER = {
    "Undervalued": 1.35,
    "Fair": 1.0,
    "Overvalued": 0.6,
}

# Minimum rows of daily history needed before the first feature row is valid
# (252-day rolling max/52w-high dominates the warmup requirement).
WARMUP_DAYS = 252


def _compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def compute_features(price_df: pd.DataFrame) -> pd.DataFrame:
    """
    price_df: DataFrame with a 'Close' column, indexed by date, ascending.
    Returns price_df with feature columns appended; rows still in the
    warmup window have NaN features (caller decides whether to drop them).
    """
    df = price_df.copy()
    close = df["Close"]

    sma200 = close.rolling(200).mean()
    sma50 = close.rolling(50).mean()
    daily_ret = close.pct_change()
    rolling_high_252 = close.rolling(252).max()

    df["dma200_dist_pct"] = (close - sma200) / sma200 * 100
    df["dma50_dist_pct"] = (close - sma50) / sma50 * 100
    df["rsi_14"] = _compute_rsi(close, 14)
    df["vol_21d_annualized_pct"] = daily_ret.rolling(21).std() * np.sqrt(252) * 100
    df["drawdown_from_52w_high_pct"] = (close - rolling_high_252) / rolling_high_252 * 100

    return df


@dataclass
class LiveSignalInputs:
    as_of: str
    close: float
    features: dict


def latest_feature_row(price_df: pd.DataFrame) -> LiveSignalInputs:
    """Compute features and return the most recent complete (non-NaN) row."""
    featured = compute_features(price_df).dropna(subset=FEATURE_COLUMNS)
    if featured.empty:
        raise ValueError("Not enough price history to compute regime features.")
    last = featured.iloc[-1]
    return LiveSignalInputs(
        as_of=str(featured.index[-1].date()),
        close=float(last["Close"]),
        features={col: float(last[col]) for col in FEATURE_COLUMNS},
    )
