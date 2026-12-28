"""
Diversification analysis engine.

Phase 3 (current): rule-based scoring using concentration thresholds
(Herfindahl-Hirschman Index style) across asset classes and sectors.

Phase 5 (future ML upgrade): replace `compute_diversification_score`
internals with a model trained on correlation/covariance structures,
and use clustering (K-means) to detect "hidden overlap" between
holdings that look diversified by sector label but move together.
The function signatures below are kept stable so the API layer and
frontend won't need to change when the ML model is swapped in.
"""
from collections import defaultdict
from typing import Dict, List


def _herfindahl_index(weights: List[float]) -> float:
    """Sum of squared weights (0-1 scale). 1.0 = fully concentrated, ~0 = fully diversified."""
    return sum(w ** 2 for w in weights)


def compute_diversification_score(holdings: List[dict]) -> dict:
    """
    holdings: list of dicts with keys: asset_type, sector, current_value
    Returns a diagnostic breakdown + an overall score (0-100, higher = better diversified).
    """
    total_value = sum(h.get("current_value") or 0 for h in holdings)
    if total_value <= 0:
        return {
            "overall_score": 0,
            "asset_class_breakdown": {},
            "sector_breakdown": {},
            "warnings": ["Portfolio has no valid current value data yet."],
        }

    asset_class_values: Dict[str, float] = defaultdict(float)
    sector_values: Dict[str, float] = defaultdict(float)

    for h in holdings:
        value = h.get("current_value") or 0
        asset_class_values[h["asset_type"]] += value
        sector = h.get("sector") or "Unclassified"
        sector_values[sector] += value

    asset_class_weights = [v / total_value for v in asset_class_values.values()]
    sector_weights = [v / total_value for v in sector_values.values()]

    asset_class_hhi = _herfindahl_index(asset_class_weights)
    sector_hhi = _herfindahl_index(sector_weights)

    # Combine both HHIs (equal weight) and invert so higher = more diversified.
    combined_hhi = (asset_class_hhi + sector_hhi) / 2
    overall_score = round(max(0.0, (1 - combined_hhi)) * 100, 1)

    warnings = []
    for sector, value in sector_values.items():
        pct = (value / total_value) * 100
        if pct > 30:
            warnings.append(
                f"'{sector}' makes up {pct:.1f}% of your portfolio — high concentration risk."
            )
    for asset_class, value in asset_class_values.items():
        pct = (value / total_value) * 100
        if pct > 70:
            warnings.append(
                f"'{asset_class}' makes up {pct:.1f}% of your portfolio — consider diversifying "
                f"across other asset classes."
            )

    return {
        "overall_score": overall_score,
        "asset_class_breakdown": {
            k: round((v / total_value) * 100, 1) for k, v in asset_class_values.items()
        },
        "sector_breakdown": {
            k: round((v / total_value) * 100, 1) for k, v in sector_values.items()
        },
        "warnings": warnings,
    }
