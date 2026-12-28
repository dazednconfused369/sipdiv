from datetime import date

from pydantic import BaseModel, ConfigDict


class FundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    amfi_code: str


class OverlapStockRow(BaseModel):
    stock_name: str
    ticker: str | None
    fund1_weight: float
    fund2_weight: float
    overlap_weight: float


class OverlapSummary(BaseModel):
    fund1_id: int
    fund1_name: str
    fund1_total_pct: float
    fund2_id: int
    fund2_name: str
    fund2_total_pct: float
    as_of_date: date | None
    fund1_unique_pct: float
    common_pct_fund1: float
    common_pct_fund2: float
    fund2_unique_pct: float
    total_overlap_pct: float
    overlapping_stocks: list[OverlapStockRow]
