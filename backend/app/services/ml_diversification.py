"""
ML-based diversification analysis using price correlation & clustering.

This is the Phase 5 upgrade for the rule-based `diversification.py` engine.
Where the rule-based version only looks at declared sector/asset-class
labels, this module looks at how holdings actually move together in the
market — catching cases where two stocks are labeled as different sectors
but are highly correlated (e.g. a bank and an NBFC, both rate-sensitive),
or where "same sector" holdings actually diverge in behavior.

Approach
--------
1. Fetch a year of historical daily returns for all priceable holdings
   (equity / ETF / mutual fund — cash and bonds are excluded since they
   don't have comparable market price series).
2. Compute the pairwise return-correlation matrix.
3. Cluster holdings using hierarchical (agglomerative) clustering on a
   correlation-based distance metric (distance = 1 - correlation), with a
   distance THRESHOLD rather than a fixed cluster count, so the number of
   "effective" behavioral clusters is discovered from the data itself
   rather than guessed upfront.
4. Score diversification based on portfolio-value concentration across
   these behavioral clusters (a correlation-aware analogue of the
   sector-based Herfindahl score in `diversification.py`), and separately
   flag "hidden overlap" pairs: holdings with different sector labels but
   high return correlation.

The network-fetching step and the pure clustering math are split into two
functions (`analyze_correlation_clusters` and `_cluster_from_returns`) so
the clustering logic can be unit-tested with synthetic data, independent
of live market access.
"""
import itertools
from typing import List

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering

from app.services.market_data import get_historical_returns

# Holdings with pairwise correlation below (1 - threshold) get grouped into
# the same behavioral cluster. threshold=0.45 groups anything correlated
# above ~0.55, a reasonably strong co-movement threshold for equities.
CORRELATION_DISTANCE_THRESHOLD = 0.45

# Pairs at or above this correlation are flagged as "hidden overlap" when
# their declared sectors differ.
HIDDEN_OVERLAP_CORRELATION_THRESHOLD = 0.7

# Need at least this many trading days of overlapping history to trust a
# correlation estimate.
MIN_HISTORY_DAYS = 30

PRICEABLE_ASSET_TYPES = ("equity", "etf", "mutual_fund")


def _insufficient(message: str) -> dict:
    return {
        "status": "insufficient_data",
        "message": message,
        "clusters": [],
        "hidden_overlap_warnings": [],
        "effective_diversification_score": None,
        "correlation_matrix": {},
        "tickers_analyzed": [],
    }


def _cluster_from_returns(returns_df: pd.DataFrame, priceable_holdings: List[dict]) -> dict:
    """Pure function: given a returns DataFrame (columns = tickers) and the
    corresponding holding dicts, compute clusters, scores, and warnings.
    Kept separate from network I/O so it can be unit-tested with synthetic
    return series."""
    returns_df = returns_df.dropna(axis=1, thresh=MIN_HISTORY_DAYS)
    if returns_df.shape[1] < 2:
        return _insufficient(
            "Could not fetch enough historical price data for these holdings to compute "
            "correlations. This requires live internet access to Yahoo Finance."
        )

    corr_matrix = returns_df.corr().fillna(0)
    tickers = list(corr_matrix.columns)

    distance_matrix = np.clip(1 - corr_matrix.values, 0, None)
    np.fill_diagonal(distance_matrix, 0)

    if len(tickers) == 2:
        # AgglomerativeClustering needs >=2 samples; with exactly 2, decide
        # directly from the distance rather than invoking the clusterer.
        labels = [0, 0] if distance_matrix[0, 1] <= CORRELATION_DISTANCE_THRESHOLD else [0, 1]
    else:
        clustering = AgglomerativeClustering(
            metric="precomputed",
            linkage="average",
            distance_threshold=CORRELATION_DISTANCE_THRESHOLD,
            n_clusters=None,
        )
        labels = clustering.fit_predict(distance_matrix)

    ticker_lookup = {h["ticker"].upper(): h for h in priceable_holdings}

    clusters_map = {}
    for ticker, label in zip(tickers, labels):
        holding = ticker_lookup.get(ticker)
        if not holding:
            continue
        clusters_map.setdefault(int(label), []).append(holding)

    total_value = sum(h.get("current_value") or 0 for h in priceable_holdings)

    clusters_out = []
    for cluster_id, members in clusters_map.items():
        cluster_value = sum(h.get("current_value") or 0 for h in members)
        clusters_out.append({
            "cluster_id": cluster_id,
            "tickers": [m["ticker"] for m in members],
            "sectors": sorted({m.get("sector") or "Unclassified" for m in members}),
            "portfolio_pct": round((cluster_value / total_value) * 100, 1) if total_value else 0,
        })
    clusters_out.sort(key=lambda c: -c["portfolio_pct"])

    # Correlation-aware concentration score: Herfindahl index over cluster
    # value-weights, inverted so higher = more genuinely diversified.
    weights = [c["portfolio_pct"] / 100 for c in clusters_out]
    hhi = sum(w ** 2 for w in weights)
    effective_score = round(max(0.0, (1 - hhi)) * 100, 1)

    hidden_overlap_warnings = []
    for t_a, t_b in itertools.combinations(tickers, 2):
        holding_a = ticker_lookup.get(t_a)
        holding_b = ticker_lookup.get(t_b)
        if not holding_a or not holding_b:
            continue
        sector_a = holding_a.get("sector") or "Unclassified"
        sector_b = holding_b.get("sector") or "Unclassified"
        if sector_a == sector_b:
            continue
        correlation = corr_matrix.loc[t_a, t_b]
        if correlation >= HIDDEN_OVERLAP_CORRELATION_THRESHOLD:
            hidden_overlap_warnings.append(
                f"{t_a} ({sector_a}) and {t_b} ({sector_b}) are labeled as different sectors but "
                f"moved together {correlation * 100:.0f}% of the time over the past year — they "
                f"may not be diversifying your portfolio as much as their labels suggest."
            )

    correlation_table = {
        t: {t2: round(float(corr_matrix.loc[t, t2]), 2) for t2 in tickers} for t in tickers
    }

    return {
        "status": "ok",
        "message": None,
        "clusters": clusters_out,
        "hidden_overlap_warnings": hidden_overlap_warnings,
        "effective_diversification_score": effective_score,
        "correlation_matrix": correlation_table,
        "tickers_analyzed": tickers,
    }


async def analyze_correlation_clusters(holdings: List[dict]) -> dict:
    """
    holdings: list of dicts with keys: ticker, sector, asset_type, current_value
    Returns cluster breakdown, hidden-overlap warnings, and an effective
    (correlation-aware) diversification score.
    """
    priceable = [h for h in holdings if h.get("asset_type") in PRICEABLE_ASSET_TYPES]
    tickers = list({h["ticker"].upper() for h in priceable})

    if len(tickers) < 2:
        return _insufficient(
            "Need at least 2 priced holdings (equity/ETF/mutual fund) to run correlation analysis."
        )

    returns_df = await get_historical_returns(tickers, period="1y")
    return _cluster_from_returns(returns_df, priceable)
