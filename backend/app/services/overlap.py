from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fund import Fund, Holding


def _match_key(stock_name: str, ticker: str | None, isin: str | None) -> str:
    """Stocks are matched on ISIN when available (the unambiguous security
    identifier), then ticker, then a normalized stock name so minor
    casing/whitespace differences don't hide a match."""
    if isin:
        return f"I:{isin.strip().upper()}"
    if ticker:
        return f"T:{ticker.strip().upper()}"
    return f"N:{stock_name.strip().upper()}"


async def _latest_as_of_date(db: AsyncSession, fund_id: int):
    result = await db.execute(select(func.max(Holding.as_of_date)).where(Holding.fund_id == fund_id))
    return result.scalar()


async def _holdings_as_of(db: AsyncSession, fund_id: int, as_of_date):
    if as_of_date is None:
        return []
    result = await db.execute(
        select(Holding).where(Holding.fund_id == fund_id, Holding.as_of_date == as_of_date)
    )
    return result.scalars().all()


async def compute_overlap(db: AsyncSession, fund1_id: int, fund2_id: int) -> dict | None:
    fund1 = await db.get(Fund, fund1_id)
    fund2 = await db.get(Fund, fund2_id)
    if fund1 is None or fund2 is None:
        return None

    date1 = await _latest_as_of_date(db, fund1_id)
    date2 = await _latest_as_of_date(db, fund2_id)

    holdings1 = await _holdings_as_of(db, fund1_id, date1)
    holdings2 = await _holdings_as_of(db, fund2_id, date2)

    by_key1 = {_match_key(h.stock_name, h.ticker, h.isin): h for h in holdings1}
    by_key2 = {_match_key(h.stock_name, h.ticker, h.isin): h for h in holdings2}

    fund1_total = float(sum(h.weight_percentage for h in holdings1))
    fund2_total = float(sum(h.weight_percentage for h in holdings2))

    common_keys = set(by_key1) & set(by_key2)

    rows = []
    total_overlap = 0.0
    for key in common_keys:
        h1, h2 = by_key1[key], by_key2[key]
        w1, w2 = float(h1.weight_percentage), float(h2.weight_percentage)
        overlap = min(w1, w2)
        total_overlap += overlap
        rows.append(
            {
                "stock_name": h1.stock_name,
                "ticker": h1.ticker or h2.ticker,
                "fund1_weight": round(w1, 2),
                "fund2_weight": round(w2, 2),
                "overlap_weight": round(overlap, 2),
            }
        )
    rows.sort(key=lambda r: r["overlap_weight"], reverse=True)

    return {
        "fund1_id": fund1.id,
        "fund1_name": fund1.name,
        "fund1_total_pct": round(fund1_total, 2),
        "fund2_id": fund2.id,
        "fund2_name": fund2.name,
        "fund2_total_pct": round(fund2_total, 2),
        "as_of_date": date1 or date2,
        "fund1_unique_pct": round(max(fund1_total - total_overlap, 0.0), 2),
        "common_pct_fund1": round(total_overlap, 2),
        "common_pct_fund2": round(total_overlap, 2),
        "fund2_unique_pct": round(max(fund2_total - total_overlap, 0.0), 2),
        "total_overlap_pct": round(total_overlap, 2),
        "overlapping_stocks": rows,
    }
