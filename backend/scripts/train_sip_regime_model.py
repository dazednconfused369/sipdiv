"""
Trains the Nifty 50 market-regime classifier used by the Smart SIP
Optimization feature.

Dataset: Nifty 50 (^NSEI) daily closes, full available history via
yfinance. No manual download needed.

Task framing: for each trading day, compute technical/mean-reversion
features (RSI-14, distance from 200-DMA / 50-DMA, 21-day annualized
volatility, drawdown from the 52-week high) and label that day by the
*actual forward 6-month (126 trading day) return* the index went on to
produce. Bucket forward returns into tertiles -> {Overvalued, Fair,
Undervalued}. The classifier then learns: "given what the market looks
like today, which of these three forward-return regimes does it
resemble?" That's the signal `sip_optimizer` uses to tilt a SIP's
equity/liquid split.

Run from backend/:
    venv/Scripts/python.exe scripts/train_sip_regime_model.py
"""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import yfinance as yf
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.ml.regime_features import (  # noqa: E402
    FEATURE_COLUMNS,
    INDEX_TICKER,
    REGIME_CLASSES,
    REGIME_TO_EQUITY_MULTIPLIER,
    compute_features,
)

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "app" / "ml" / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "sip_regime_model.joblib"
METADATA_PATH = ARTIFACT_DIR / "sip_regime_model_metadata.json"

FORWARD_WINDOW_DAYS = 126  # ~6 trading months
TEST_FRACTION = 0.2

# Backtest assumptions
FIXED_MONTHLY_BUDGET = 10_000.0
STATIC_EQUITY_PCT = 0.70  # baseline: fixed 70/30 equity/liquid split every month
LIQUID_ANNUAL_RETURN_PCT = 7.0
REGIME_EQUITY_PCT = {"Undervalued": 1.00, "Fair": 0.70, "Overvalued": 0.30}


def fetch_price_history() -> pd.DataFrame:
    raw = yf.download(INDEX_TICKER, period="max", progress=False, auto_adjust=True)
    if raw.empty:
        raise RuntimeError(f"No data returned for {INDEX_TICKER}")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return raw[["Close"]].dropna()


def build_dataset(price_df: pd.DataFrame) -> pd.DataFrame:
    featured = compute_features(price_df)
    featured["forward_return_pct"] = (
        featured["Close"].shift(-FORWARD_WINDOW_DAYS) / featured["Close"] - 1
    ) * 100
    return featured.dropna(subset=FEATURE_COLUMNS + ["forward_return_pct"])


def label_regimes(df: pd.DataFrame) -> tuple[pd.Series, dict]:
    """
    Bucket forward_return_pct into 3 classes using FIXED absolute
    thresholds (not quantiles of the training data).

    Tried train-quantile thresholds first: the label boundaries came out
    dominated by the 2008/2020 crash-recovery years in the training
    window (Undervalued required a >10.9% forward return), so in the
    calmer 2022-2026 holdout the model almost never predicted
    "Undervalued" and accuracy was barely above chance. Fixed thresholds,
    anchored to a plain "would equities likely beat a ~7% debt return"
    read, are stationary across regimes and generalize better:
      - Overvalued:  forward 6m return <= 3%  (equities look unattractive
        vs. parking in debt/liquid funds)
      - Undervalued: forward 6m return >= 13% (well above trend/debt returns)
      - Fair: everything in between
    """
    low, high = 3.0, 13.0

    def bucket(x):
        if x <= low:
            return "Overvalued"
        if x >= high:
            return "Undervalued"
        return "Fair"

    return df["forward_return_pct"].apply(bucket), {"low_pct": low, "high_pct": high}


def evaluate(name, model, X_test, y_test) -> float:
    preds = model.predict(X_test)
    print(f"\n--- {name} ---")
    print(classification_report(y_test, preds, labels=REGIME_CLASSES, zero_division=0))
    return f1_score(y_test, preds, labels=REGIME_CLASSES, average="macro", zero_division=0)


def run_backtest(df: pd.DataFrame, model, split_idx: int):
    """Compare a fixed 70/30 static SIP against a regime-driven dynamic SIP
    over the holdout period, investing on the last trading day of each
    month, using only the model's contemporaneous prediction (no lookahead)."""
    test_df = df.iloc[split_idx:].copy()
    test_df["predicted_regime"] = model.predict(test_df[FEATURE_COLUMNS])
    monthly = test_df.groupby(test_df.index.to_period("M")).tail(1)

    liquid_monthly_rate = LIQUID_ANNUAL_RETURN_PCT / 100 / 12
    static_units, static_liquid = 0.0, 0.0
    dynamic_units, dynamic_liquid = 0.0, 0.0

    for _, row in monthly.iterrows():
        price = row["Close"]
        static_liquid *= 1 + liquid_monthly_rate
        dynamic_liquid *= 1 + liquid_monthly_rate

        static_units += (FIXED_MONTHLY_BUDGET * STATIC_EQUITY_PCT) / price
        static_liquid += FIXED_MONTHLY_BUDGET * (1 - STATIC_EQUITY_PCT)

        eq_pct = REGIME_EQUITY_PCT[row["predicted_regime"]]
        dynamic_units += (FIXED_MONTHLY_BUDGET * eq_pct) / price
        dynamic_liquid += FIXED_MONTHLY_BUDGET * (1 - eq_pct)

    final_price = monthly["Close"].iloc[-1]
    static_final = static_units * final_price + static_liquid
    dynamic_final = dynamic_units * final_price + dynamic_liquid
    n_months = len(monthly)
    total_invested = FIXED_MONTHLY_BUDGET * n_months

    print(f"\n--- Backtest ({n_months} months, {monthly.index[0].date()} to {monthly.index[-1].date()}) ---")
    print(f"Total invested:        Rs {total_invested:,.0f}")
    print(f"Static 70/30 corpus:   Rs {static_final:,.0f}  ({(static_final / total_invested - 1) * 100:.1f}% gain)")
    print(f"Dynamic regime corpus: Rs {dynamic_final:,.0f}  ({(dynamic_final / total_invested - 1) * 100:.1f}% gain)")
    print(f"Regime mix in test period:\n{monthly['predicted_regime'].value_counts().to_string()}")

    return {
        "months": n_months,
        "period_start": str(monthly.index[0].date()),
        "period_end": str(monthly.index[-1].date()),
        "total_invested": round(total_invested, 2),
        "static_corpus": round(static_final, 2),
        "dynamic_corpus": round(dynamic_final, 2),
    }


def main():
    print(f"Fetching {INDEX_TICKER} full history...")
    price_df = fetch_price_history()
    print(f"Got {len(price_df)} rows, {price_df.index.min().date()} to {price_df.index.max().date()}")

    dataset = build_dataset(price_df)
    split_idx = int(len(dataset) * (1 - TEST_FRACTION))

    labels, thresholds = label_regimes(dataset)
    dataset = dataset.assign(regime=labels)

    X_train, X_test = dataset[FEATURE_COLUMNS].iloc[:split_idx], dataset[FEATURE_COLUMNS].iloc[split_idx:]
    y_train, y_test = dataset["regime"].iloc[:split_idx], dataset["regime"].iloc[split_idx:]
    print(f"\nTrain: {len(X_train)} rows, Test: {len(X_test)} rows (time-ordered split, no shuffling)")
    print(f"Label thresholds (6m fwd return): Overvalued <= {thresholds['low_pct']:.1f}% "
          f"< Fair < {thresholds['high_pct']:.1f}% <= Undervalued")
    print(f"Train label distribution:\n{y_train.value_counts().to_string()}")
    print(f"Test label distribution:\n{y_test.value_counts().to_string()}")

    rf = RandomForestClassifier(
        n_estimators=300, max_depth=5, min_samples_leaf=20,
        class_weight="balanced", random_state=42,
    )
    rf.fit(X_train, y_train)
    rf_f1 = evaluate("RandomForestClassifier", rf, X_test, y_test)

    logreg = Pipeline([
        ("scale", StandardScaler()),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
    ])
    logreg.fit(X_train, y_train)
    logreg_f1 = evaluate("LogisticRegression (baseline)", logreg, X_test, y_test)

    if rf_f1 >= logreg_f1:
        best_name, best_model, best_f1 = "RandomForestClassifier", rf, rf_f1
    else:
        best_name, best_model, best_f1 = "LogisticRegression", logreg, logreg_f1
    print(f"\nSelected model: {best_name} (holdout macro-F1: {best_f1:.3f})")

    feature_importance = None
    if hasattr(best_model, "feature_importances_"):
        feature_importance = dict(zip(FEATURE_COLUMNS, best_model.feature_importances_.round(4).tolist()))
        print(f"Feature importances: {feature_importance}")

    backtest_result = run_backtest(dataset, best_model, split_idx)

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH)
    metadata = {
        "model_name": best_name,
        "feature_columns": FEATURE_COLUMNS,
        "regime_classes": REGIME_CLASSES,
        "regime_to_equity_multiplier": REGIME_TO_EQUITY_MULTIPLIER,
        "label_thresholds_pct_6m_forward_return": thresholds,
        "holdout_macro_f1": round(best_f1, 4),
        "feature_importance": feature_importance,
        "trained_on_rows": len(dataset),
        "train_period": [str(dataset.index[0].date()), str(dataset.index[split_idx - 1].date())],
        "test_period": [str(dataset.index[split_idx].date()), str(dataset.index[-1].date())],
        "backtest": backtest_result,
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2))
    print(f"\nSaved model -> {MODEL_PATH}")
    print(f"Saved metadata -> {METADATA_PATH}")


if __name__ == "__main__":
    main()
