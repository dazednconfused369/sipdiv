"""
Populates the `funds` table from AMFI's public NAVAll.txt bulk file
(https://www.amfiindia.com/spreadsheet/NAVAll.txt) — a free, unauthenticated
feed that lists every live mutual fund scheme in India grouped under section
headers such as "Open Ended Schemes ( Equity Scheme - Mid Cap Fund )".

That grouping is what feeds the Category dropdown, and each row's Scheme
Code becomes `amfi_code`.

NOTE: NAVAll.txt gives fund identity (name/category/code) and NAV, not
stock-level portfolio holdings — AMCs don't publish those as a free JSON
API, only as monthly XLS/PDF portfolio disclosures. Run
`seed_sample_holdings.py` after this script to populate demo holdings data
for the overlap calculator, or point it at your own holdings vendor feed.

Run from backend/:
    venv/Scripts/python.exe scripts/fetch_fund_master.py
"""
import asyncio
import sys
from pathlib import Path

import httpx
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.db.postgres import async_session_factory, init_postgres_models  # noqa: E402
from app.models.fund import Fund  # noqa: E402

NAV_ALL_URL = "https://www.amfiindia.com/spreadsheet/NAVAll.txt"


def parse_nav_all(text: str) -> list[dict]:
    """NAVAll.txt is semicolon-delimited. Category section headers have no
    semicolons; data rows have 6 fields:
    Scheme Code;ISIN Div Payout/Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date
    """
    funds = []
    current_category = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if ";" not in line:
            # e.g. "Open Ended Schemes ( Equity Scheme - Mid Cap Fund )"
            current_category = line.strip("() ").replace("Open Ended Schemes", "").strip("- ").strip()
            continue
        fields = line.split(";")
        if len(fields) < 5 or not current_category:
            continue
        scheme_code, _isin1, _isin2, scheme_name = fields[0], fields[1], fields[2], fields[3]
        if not scheme_code.isdigit():
            continue
        funds.append({"amfi_code": scheme_code, "name": scheme_name.strip(), "category": current_category})
    return funds


async def upsert_funds(funds: list[dict]) -> tuple[int, int]:
    created, updated = 0, 0
    async with async_session_factory() as db:
        for f in funds:
            result = await db.execute(select(Fund).where(Fund.amfi_code == f["amfi_code"]))
            existing = result.scalar_one_or_none()
            if existing:
                existing.name = f["name"]
                existing.category = f["category"]
                updated += 1
            else:
                db.add(Fund(**f))
                created += 1
        await db.commit()
    return created, updated


async def main():
    await init_postgres_models()

    print(f"Fetching {NAV_ALL_URL} ...")
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(NAV_ALL_URL)
        resp.raise_for_status()

    funds = parse_nav_all(resp.text)
    print(f"Parsed {len(funds)} schemes.")

    created, updated = await upsert_funds(funds)
    print(f"Done. Inserted {created}, updated {updated}.")


if __name__ == "__main__":
    asyncio.run(main())
