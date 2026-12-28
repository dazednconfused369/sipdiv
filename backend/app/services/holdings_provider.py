from datetime import date, datetime
from typing import Any

import httpx

from app.core.config import settings

BASE_URL = f"https://{settings.rapidapi_host}"


class HoldingsFetchError(Exception):
    pass


def _parse_snapshot_date(raw: str | None) -> date:
    if not raw:
        return date.today()
    return datetime.strptime(raw, "%Y-%m-%d").date()


def _normalize_category(raw: str) -> str:
    """The API returns categories like "Open Ended Schemes(Equity Scheme -
    Large Cap Fund)" — strip the wrapper so the dropdown shows "Equity
    Scheme - Large Cap Fund"."""
    return raw.replace("Open Ended Schemes", "").strip("() ").strip()


async def fetch_fund_holdings(amfi_code: str) -> dict[str, Any]:
    """Fetches live scheme detail + stock-level holdings for one fund from
    the RapidAPI "Indian Mutual Fund Portfolio Holding" API and normalizes
    it into the shape our upsert code expects.
    """
    if not settings.rapidapi_key:
        raise HoldingsFetchError("RAPIDAPI_KEY is not configured.")

    url = f"{BASE_URL}/funds/{amfi_code}/holdings"
    headers = {
        "accept": "application/json",
        "x-rapidapi-host": settings.rapidapi_host,
        "x-rapidapi-key": settings.rapidapi_key,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=headers)
        if resp.status_code == 404:
            raise HoldingsFetchError(f"No holdings data found for AMFI code {amfi_code}.")
        resp.raise_for_status()
        payload = resp.json()

    raw_holdings = [h for h in payload.get("holdings", []) if h.get("weight_pct") is not None]

    # Despite the field name, this API reports weight_pct as a 0-1 fraction
    # (e.g. 0.0851 for 8.51%) rather than a percentage — confirmed by the
    # per-fund holdings summing to ~1.0, in line with the fund's equity_pct
    # snapshot. Detect the scale rather than assuming it, in case that
    # changes or varies by fund.
    total_raw_weight = sum(h["weight_pct"] for h in raw_holdings)
    scale = 100 if raw_holdings and total_raw_weight < 5 else 1

    holdings = [
        {
            "stock_name": h["name"],
            "ticker": h.get("ticker"),
            "isin": h.get("isin"),
            "weight_percentage": round(h["weight_pct"] * scale, 3),
        }
        for h in raw_holdings
    ]

    return {
        "amfi_code": payload["amfi_code"],
        "name": payload["scheme_name"],
        "category": _normalize_category(payload["category"]),
        "as_of_date": _parse_snapshot_date(payload.get("snapshot", {}).get("snapshot_date")),
        "holdings": holdings,
    }
