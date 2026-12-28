from pydantic import BaseModel, Field


class SIPDateRecommendationIn(BaseModel):
    scheme_code: int = Field(..., gt=0)
    monthly_amount: float = Field(..., gt=0)
    investment_month: str = Field(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class SIPDateRecommendationOut(BaseModel):
    scheme_code: int
    scheme_name: str
    investment_month: str
    monthly_amount: float
    recommended_day: int
    recommended_date: str
    predicted_relative_advantage_pct: float
    fixed_day: int
    fixed_day_predicted_relative_advantage_pct: float
    predicted_difference_vs_fixed_day_pct: float
    candidate_dates: list[dict]
    feature_data_as_of: str
    history_observations: int
    within_training_scope: bool
    caveats: list[str]
    note: str
