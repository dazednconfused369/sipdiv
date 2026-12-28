from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.services.market_data import get_current_price

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/price/{ticker}")
async def get_price(ticker: str, user: dict = Depends(get_current_user)):
    price = await get_current_price(ticker)
    return {"ticker": ticker.upper(), "price": price}
