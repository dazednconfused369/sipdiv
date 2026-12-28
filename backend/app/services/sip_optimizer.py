"""
SIP (Systematic Investment Plan) optimizer.

Phase 3 (current): rule-based allocation across broad categories based on
risk appetite, age, and investment horizon — a simplified version of
common financial-advisory heuristics (e.g. "100 minus age" equity allocation).

Smart SIP (dynamic scaling): `generate_allocation` optionally takes a
`market_signal` dict (from app.services.sip_market_signal.get_market_signal,
backed by the trained regime classifier in app/ml/) and tilts the
equity/defensive split before the base rule allocation is finalized —
"buy the dip" pulls from the defensive sleeve into equity when the
market looks Undervalued, and scales equity back into a Liquid Fund when
it looks Overvalued. See _apply_market_regime_tilt.

Phase 5 (future ML upgrade): swap `generate_allocation` internals with an
optimizer that uses PyPortfolioOpt (Efficient Frontier / max Sharpe) over
historical returns fetched via market_data.get_historical_returns, and/or
a model that predicts expected returns per category. The API layer and
schemas already return a category+rationale structure that will still work.
"""
from typing import List, Optional

# Approximate long-term average annual returns by category (illustrative, for projections only)
CATEGORY_RETURN_ASSUMPTIONS = {
    "Large Cap Equity": 11.0,
    "Mid Cap Equity": 13.0,
    "Small Cap Equity": 14.5,
    "Debt / Bonds": 7.0,
    "Gold": 8.0,
    "International Equity": 10.0,
    "Liquid Fund": 6.5,
}

EQUITY_CATEGORIES = ["Large Cap Equity", "Mid Cap Equity", "Small Cap Equity", "International Equity"]
DEFENSIVE_CATEGORIES = ["Debt / Bonds", "Gold"]
DEFENSIVE_FLOOR_PCT = 5.0  # never drain the defensive sleeve below this combined %

RISK_PROFILES = {
    "low": {
        "Large Cap Equity": 30,
        "Debt / Bonds": 50,
        "Gold": 15,
        "International Equity": 5,
    },
    "moderate": {
        "Large Cap Equity": 35,
        "Mid Cap Equity": 20,
        "Debt / Bonds": 25,
        "Gold": 10,
        "International Equity": 10,
    },
    "high": {
        "Large Cap Equity": 25,
        "Mid Cap Equity": 25,
        "Small Cap Equity": 20,
        "Debt / Bonds": 10,
        "Gold": 5,
        "International Equity": 15,
    },
}

RATIONALE = {
    "Large Cap Equity": "Stable, established companies — core long-term growth with lower volatility.",
    "Mid Cap Equity": "Higher growth potential than large caps, with moderate additional risk.",
    "Small Cap Equity": "Highest growth potential; included for longer horizons and higher risk tolerance.",
    "Debt / Bonds": "Cushions volatility and provides stability, especially closer to your goal date.",
    "Gold": "Hedge against inflation and market downturns; low correlation with equities.",
    "International Equity": "Geographic diversification reduces dependence on the Indian market alone.",
    "Liquid Fund": "Parked here while the market looks overvalued — low risk, ready to redeploy into equity.",
}


def _adjust_for_horizon(allocation: dict, duration_years: int) -> dict:
    """Shift slightly toward debt for short horizons, toward equity for long horizons."""
    allocation = allocation.copy()
    if duration_years < 3:
        # Short horizon: de-risk further regardless of stated risk appetite
        shift = min(20, allocation.get("Large Cap Equity", 0) + allocation.get("Mid Cap Equity", 0) + allocation.get("Small Cap Equity", 0))
        allocation["Debt / Bonds"] = allocation.get("Debt / Bonds", 0) + shift * 0.5
        for eq_cat in ["Large Cap Equity", "Mid Cap Equity", "Small Cap Equity"]:
            if eq_cat in allocation:
                allocation[eq_cat] = max(0, allocation[eq_cat] - (shift * 0.5 / 3))
    elif duration_years > 10:
        # Long horizon: can tilt slightly more toward equity growth
        allocation["Debt / Bonds"] = max(5, allocation.get("Debt / Bonds", 0) - 5)
        allocation["Mid Cap Equity"] = allocation.get("Mid Cap Equity", 0) + 5

    # Normalize to sum to 100
    total = sum(allocation.values())
    return {k: (v / total) * 100 for k, v in allocation.items()}


def _apply_market_regime_tilt(allocation: dict, equity_multiplier: float) -> dict:
    """
    Tilts a finalized allocation toward or away from equity based on the
    market-regime signal's equity_multiplier (>1 = Undervalued/buy-the-dip,
    <1 = Overvalued/de-risk, ==1 = Fair/no change). Value is only ever moved
    between existing categories, so the total always still sums to 100.
    """
    if equity_multiplier == 1.0:
        return allocation

    allocation = allocation.copy()
    equity_cats = [c for c in EQUITY_CATEGORIES if allocation.get(c, 0) > 0]
    equity_total = sum(allocation.get(c, 0) for c in equity_cats)
    if equity_total <= 0:
        return allocation

    if equity_multiplier > 1.0:
        # Buying the dip: pull from the defensive sleeve into equity, but
        # never drain it below DEFENSIVE_FLOOR_PCT combined.
        defensive_cats = [c for c in DEFENSIVE_CATEGORIES if allocation.get(c, 0) > 0]
        defensive_total = sum(allocation.get(c, 0) for c in defensive_cats)
        target_increase = equity_total * (equity_multiplier - 1.0)
        shift = min(target_increase, max(0.0, defensive_total - DEFENSIVE_FLOOR_PCT))
        if shift > 0 and defensive_total > 0:
            for c in defensive_cats:
                allocation[c] -= shift * (allocation[c] / defensive_total)
            for c in equity_cats:
                allocation[c] += shift * (allocation[c] / equity_total)
    else:
        # Overvalued: scale equity down, park the freed amount in a Liquid Fund.
        shift = equity_total * (1.0 - equity_multiplier)
        for c in equity_cats:
            allocation[c] -= shift * (allocation[c] / equity_total)
        allocation["Liquid Fund"] = allocation.get("Liquid Fund", 0) + shift

    return allocation


def generate_allocation(monthly_amount: float, duration_years: int, risk_appetite: str,
                         expected_annual_return_override: float = None,
                         market_signal: Optional[dict] = None) -> dict:
    base_allocation = RISK_PROFILES.get(risk_appetite, RISK_PROFILES["moderate"])
    adjusted = _adjust_for_horizon(base_allocation, duration_years)

    if market_signal:
        adjusted = _apply_market_regime_tilt(adjusted, market_signal["equity_multiplier"])

    allocations: List[dict] = []
    weighted_return = 0.0
    for category, pct in adjusted.items():
        monthly = round((pct / 100) * monthly_amount, 2)
        allocations.append({
            "category": category,
            "allocation_pct": round(pct, 1),
            "monthly_amount": monthly,
            "rationale": RATIONALE.get(category, ""),
        })
        weighted_return += (pct / 100) * CATEGORY_RETURN_ASSUMPTIONS.get(category, 9.0)

    assumed_return = expected_annual_return_override or round(weighted_return, 2)

    # SIP future value formula: FV = P * [((1+r)^n - 1) / r] * (1+r)
    monthly_rate = assumed_return / 100 / 12
    n_months = duration_years * 12
    if monthly_rate > 0:
        projected_corpus = monthly_amount * (((1 + monthly_rate) ** n_months - 1) / monthly_rate) * (1 + monthly_rate)
    else:
        projected_corpus = monthly_amount * n_months

    return {
        "allocations": allocations,
        "assumed_annual_return_pct": assumed_return,
        "projected_corpus": round(projected_corpus, 2),
        "projected_invested": round(monthly_amount * n_months, 2),
        "market_regime": market_signal["regime"] if market_signal else None,
        "market_regime_explanation": market_signal["explanation"] if market_signal else None,
    }
