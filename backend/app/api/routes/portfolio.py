from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user
from app.db.mongodb import get_db
from app.models.portfolio import portfolio_document, portfolio_to_out
from app.schemas.portfolio import HoldingAdd, PortfolioCreate, PortfolioOut
from app.services.market_data import get_current_prices

router = APIRouter(prefix="/api/portfolios", tags=["portfolios"])


async def _enrich_holdings(holdings: list) -> tuple[list, float, float]:
    tickers = [h["ticker"] for h in holdings]
    prices = await get_current_prices(tickers) if tickers else {}

    enriched = []
    total_invested = 0.0
    total_current_value = 0.0

    for h in holdings:
        price = prices.get(h["ticker"], 0.0)
        invested_value = h["quantity"] * h["avg_buy_price"]
        current_value = h["quantity"] * price if price else invested_value
        returns_pct = (
            ((current_value - invested_value) / invested_value) * 100
            if invested_value > 0 else 0.0
        )
        enriched.append({
            **h,
            "current_price": price,
            "current_value": round(current_value, 2),
            "invested_value": round(invested_value, 2),
            "returns_pct": round(returns_pct, 2),
        })
        total_invested += invested_value
        total_current_value += current_value

    return enriched, total_invested, total_current_value


@router.post("", response_model=PortfolioOut, status_code=201)
async def create_portfolio(payload: PortfolioCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    holdings = [h.model_dump() for h in payload.holdings]
    doc = portfolio_document(user_id=str(user["_id"]), name=payload.name, holdings=holdings)
    result = await db.portfolios.insert_one(doc)
    doc["_id"] = result.inserted_id

    enriched, invested, current = await _enrich_holdings(holdings)
    return portfolio_to_out(doc, enriched, invested, current)


@router.get("", response_model=list[PortfolioOut])
async def list_portfolios(user: dict = Depends(get_current_user)):
    db = get_db()
    cursor = db.portfolios.find({"user_id": str(user["_id"])})
    results = []
    async for doc in cursor:
        enriched, invested, current = await _enrich_holdings(doc.get("holdings", []))
        results.append(portfolio_to_out(doc, enriched, invested, current))
    return results


@router.get("/{portfolio_id}", response_model=PortfolioOut)
async def get_portfolio(portfolio_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await db.portfolios.find_one({"_id": ObjectId(portfolio_id), "user_id": str(user["_id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Portfolio not found.")
    enriched, invested, current = await _enrich_holdings(doc.get("holdings", []))
    return portfolio_to_out(doc, enriched, invested, current)


@router.post("/{portfolio_id}/holdings", response_model=PortfolioOut)
async def add_holding(portfolio_id: str, payload: HoldingAdd, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await db.portfolios.find_one({"_id": ObjectId(portfolio_id), "user_id": str(user["_id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    await db.portfolios.update_one(
        {"_id": ObjectId(portfolio_id)},
        {"$push": {"holdings": payload.holding.model_dump()}},
    )
    doc = await db.portfolios.find_one({"_id": ObjectId(portfolio_id)})
    enriched, invested, current = await _enrich_holdings(doc.get("holdings", []))
    return portfolio_to_out(doc, enriched, invested, current)


@router.delete("/{portfolio_id}", status_code=204)
async def delete_portfolio(portfolio_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    result = await db.portfolios.delete_one({"_id": ObjectId(portfolio_id), "user_id": str(user["_id"])})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Portfolio not found.")
