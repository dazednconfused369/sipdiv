from datetime import datetime, timezone
from typing import List


def portfolio_document(user_id: str, name: str, holdings: List[dict]) -> dict:
    return {
        "user_id": user_id,
        "name": name,
        "holdings": holdings,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }


def portfolio_to_out(doc: dict, enriched_holdings: List[dict],
                      total_invested: float, total_current_value: float) -> dict:
    overall_returns_pct = (
        ((total_current_value - total_invested) / total_invested) * 100
        if total_invested > 0 else 0.0
    )
    return {
        "id": str(doc["_id"]),
        "user_id": doc["user_id"],
        "name": doc["name"],
        "holdings": enriched_holdings,
        "total_invested": round(total_invested, 2),
        "total_current_value": round(total_current_value, 2),
        "overall_returns_pct": round(overall_returns_pct, 2),
    }
