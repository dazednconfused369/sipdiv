"""
FALLBACK ONLY — prefer scripts/fetch_fund_holdings.py, which pulls real
live stock-level holdings from the RapidAPI "Indian Mutual Fund Portfolio
Holding" API (see RAPIDAPI_KEY in .env).

Use this script only if you don't have a RapidAPI key configured: it seeds
a small set of demo funds + fabricated holdings, modelled on real NSE
mid-cap constituents, so the overlap chart/table have something to show
locally.

Run from backend/:
    venv/Scripts/python.exe scripts/seed_sample_holdings.py
"""
import asyncio
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db.postgres import async_session_factory, init_postgres_models  # noqa: E402
from app.models.fund import Fund, Holding  # noqa: E402

AS_OF = date(2026, 8, 31)
CATEGORY = "Equity Scheme - Mid Cap Fund"

SAMPLE_FUNDS = [
    {
        "amfi_code": "DEMO-MC-001",
        "name": "Horizon Mid Cap Growth Fund",
        "holdings": [
            ("Max Healthcare Institute", "MAXHEALTH", 6.8),
            ("Persistent Systems", "PERSISTENT", 6.1),
            ("Coforge", "COFORGE", 5.4),
            ("Indian Hotels Company", "INDHOTEL", 5.0),
            ("Federal Bank", "FEDERALBNK", 4.7),
            ("Voltas", "VOLTAS", 4.3),
            ("Polycab India", "POLYCAB", 4.1),
            ("Cummins India", "CUMMINSIND", 3.8),
            ("Page Industries", "PAGEIND", 3.5),
            ("Supreme Industries", "SUPREMEIND", 3.2),
            ("Phoenix Mills", "PHOENIXLTD", 3.0),
            ("Alkem Laboratories", "ALKEM", 2.8),
        ],
    },
    {
        "amfi_code": "DEMO-MC-002",
        "name": "Zenith Mid Cap Opportunities Fund",
        "holdings": [
            ("Persistent Systems", "PERSISTENT", 5.6),
            ("Coforge", "COFORGE", 4.9),
            ("Federal Bank", "FEDERALBNK", 4.5),
            ("Max Healthcare Institute", "MAXHEALTH", 4.2),
            ("Fortis Healthcare", "FORTIS", 3.9),
            ("Voltas", "VOLTAS", 3.6),
            ("Indian Hotels Company", "INDHOTEL", 3.4),
            ("AU Small Finance Bank", "AUBANK", 3.1),
            ("Dixon Technologies", "DIXON", 2.9),
            ("Tube Investments of India", "TIINDIA", 2.7),
            ("Sundaram Finance", "SUNDARMFIN", 2.5),
            ("Trent", "TRENT", 2.3),
        ],
    },
    {
        "amfi_code": "DEMO-MC-003",
        "name": "Apex Emerging Mid Cap Fund",
        "holdings": [
            ("Dixon Technologies", "DIXON", 5.2),
            ("Trent", "TRENT", 4.8),
            ("AU Small Finance Bank", "AUBANK", 4.4),
            ("Sundaram Finance", "SUNDARMFIN", 4.0),
            ("Tube Investments of India", "TIINDIA", 3.7),
            ("Fortis Healthcare", "FORTIS", 3.5),
            ("Godfrey Phillips India", "GODFRYPHLP", 3.2),
            ("KPIT Technologies", "KPITTECH", 3.0),
            ("Blue Star", "BLUESTARCO", 2.8),
            ("City Union Bank", "CUB", 2.6),
        ],
    },
]


async def seed():
    await init_postgres_models()

    async with async_session_factory() as db:
        for fund_data in SAMPLE_FUNDS:
            result = await db.execute(select(Fund).where(Fund.amfi_code == fund_data["amfi_code"]))
            fund = result.scalar_one_or_none()
            if fund is None:
                fund = Fund(amfi_code=fund_data["amfi_code"], name=fund_data["name"], category=CATEGORY)
                db.add(fund)
                await db.flush()
            else:
                fund.name = fund_data["name"]
                fund.category = CATEGORY

            # Clear any existing holdings for this as-of date before reseeding.
            existing = await db.execute(
                select(Holding).where(Holding.fund_id == fund.id, Holding.as_of_date == AS_OF)
            )
            for h in existing.scalars().all():
                await db.delete(h)
            await db.flush()

            for stock_name, ticker, weight in fund_data["holdings"]:
                db.add(
                    Holding(
                        fund_id=fund.id,
                        stock_name=stock_name,
                        ticker=ticker,
                        weight_percentage=weight,
                        as_of_date=AS_OF,
                    )
                )

        await db.commit()

    print(f"Seeded {len(SAMPLE_FUNDS)} demo funds with holdings as of {AS_OF}.")


if __name__ == "__main__":
    asyncio.run(seed())
