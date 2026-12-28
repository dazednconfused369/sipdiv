"""
Populates `funds` + `holdings` with LIVE stock-level portfolio data from the
RapidAPI "Indian Mutual Fund Portfolio Holding" API
(indian-mutual-fund-portfolio-holding.p.rapidapi.com). Requires
RAPIDAPI_KEY to be set in backend/.env.

Unlike fetch_fund_master.py (AMFI's free NAVAll.txt — identity only, no
holdings), this hits a paid/quota-limited API per fund, so it takes an
explicit list of AMFI scheme codes rather than crawling everything.

Usage (run from backend/):
    venv/Scripts/python.exe scripts/fetch_fund_holdings.py 119598 120465 120586
    venv/Scripts/python.exe scripts/fetch_fund_holdings.py --delay 1.5 118533 118989
"""
import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db.postgres import async_session_factory, init_postgres_models  # noqa: E402
from app.models.fund import Fund, Holding  # noqa: E402
from app.services.holdings_provider import HoldingsFetchError, fetch_fund_holdings  # noqa: E402


async def upsert_fund_holdings(amfi_code: str) -> str:
    data = await fetch_fund_holdings(amfi_code)

    async with async_session_factory() as db:
        result = await db.execute(select(Fund).where(Fund.amfi_code == data["amfi_code"]))
        fund = result.scalar_one_or_none()
        if fund is None:
            fund = Fund(amfi_code=data["amfi_code"], name=data["name"], category=data["category"])
            db.add(fund)
            await db.flush()
        else:
            fund.name = data["name"]
            fund.category = data["category"]

        existing = await db.execute(
            select(Holding).where(Holding.fund_id == fund.id, Holding.as_of_date == data["as_of_date"])
        )
        for h in existing.scalars().all():
            await db.delete(h)
        await db.flush()

        for h in data["holdings"]:
            db.add(
                Holding(
                    fund_id=fund.id,
                    stock_name=h["stock_name"],
                    ticker=h.get("ticker"),
                    isin=h.get("isin"),
                    weight_percentage=h["weight_percentage"],
                    as_of_date=data["as_of_date"],
                )
            )
        await db.commit()

    return f"{data['name']} ({data['category']}) — {len(data['holdings'])} holdings as of {data['as_of_date']}"


async def main():
    parser = argparse.ArgumentParser(description="Fetch live fund holdings from RapidAPI.")
    parser.add_argument("amfi_codes", nargs="+", help="AMFI scheme codes to fetch, e.g. 119598 120465")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds to wait between requests")
    args = parser.parse_args()

    await init_postgres_models()

    for code in args.amfi_codes:
        try:
            summary = await upsert_fund_holdings(code)
            print(f"[{code}] OK — {summary}")
        except HoldingsFetchError as e:
            print(f"[{code}] SKIPPED — {e}")
        await asyncio.sleep(args.delay)


if __name__ == "__main__":
    asyncio.run(main())
