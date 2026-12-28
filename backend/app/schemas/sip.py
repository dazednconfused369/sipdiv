from typing import List, Optional

from pydantic import BaseModel, Field


class SIPGoalIn(BaseModel):
    monthly_amount: float = Field(..., gt=0, description="Total monthly SIP budget in INR")
    duration_years: int = Field(..., gt=0, le=50)
    goal_name: Optional[str] = Field(None, description="e.g. Retirement, House, Education")
    expected_annual_return_pct: Optional[float] = Field(
        None, description="Optional override; otherwise estimated from risk profile"
    )
    dynamic: bool = Field(
        True, description="If true, tilt the allocation using the live market-regime signal (Smart SIP)"
    )


class SIPAllocationItem(BaseModel):
    category: str  # e.g. Large Cap, Mid Cap, Small Cap, Debt, Gold, International
    allocation_pct: float
    monthly_amount: float
    rationale: str


class SIPPlanOut(BaseModel):
    id: str
    user_id: str
    goal_name: Optional[str]
    monthly_amount: float
    duration_years: int
    risk_appetite: str
    allocations: List[SIPAllocationItem]
    projected_corpus: float
    projected_invested: float
    assumed_annual_return_pct: float
    market_regime: Optional[str] = None
    market_regime_explanation: Optional[str] = None
