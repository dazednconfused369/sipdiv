from typing import List, Optional

from pydantic import BaseModel, Field


class HoldingIn(BaseModel):
    ticker: str = Field(..., description="NSE ticker symbol, e.g. RELIANCE, TCS, INFY")
    asset_type: str = Field(..., pattern="^(equity|mutual_fund|etf|gold|bond|cash)$")
    sector: Optional[str] = Field(None, description="e.g. IT, Banking, FMCG, Energy")
    quantity: float = Field(..., gt=0)
    avg_buy_price: float = Field(..., ge=0)


class HoldingOut(HoldingIn):
    current_price: Optional[float] = None
    current_value: Optional[float] = None
    invested_value: Optional[float] = None
    returns_pct: Optional[float] = None


class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    holdings: List[HoldingIn] = []


class PortfolioOut(BaseModel):
    id: str
    user_id: str
    name: str
    holdings: List[HoldingOut]
    total_invested: Optional[float] = None
    total_current_value: Optional[float] = None
    overall_returns_pct: Optional[float] = None


class HoldingAdd(BaseModel):
    holding: HoldingIn
