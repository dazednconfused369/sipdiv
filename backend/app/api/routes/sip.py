from bson import ObjectId
from bson.errors import InvalidId
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.deps import get_current_user
from app.db.mongodb import get_db
from app.schemas.sip import SIPGoalIn, SIPPlanOut
from app.schemas.sip_date import SIPDateRecommendationIn, SIPDateRecommendationOut
from app.services.sip_date_recommender import recommend, search_schemes
from app.services.sip_market_signal import get_market_signal
from app.services.sip_optimizer import generate_allocation

router = APIRouter(prefix="/api/sip", tags=["sip"])


@router.get("/date-schemes")
async def date_schemes(q: str = Query(..., min_length=2, max_length=80), user: dict = Depends(get_current_user)):
    try:
        return await search_schemes(q.strip())
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Mutual fund scheme search is temporarily unavailable.") from exc


@router.post("/date-recommendation", response_model=SIPDateRecommendationOut)
async def date_recommendation(payload: SIPDateRecommendationIn, request: Request,
                              user: dict = Depends(get_current_user)):
    model = getattr(request.app.state, "sip_buy_date_model", None)
    if model is None:
        raise HTTPException(status_code=503, detail="SIP date recommendation model is unavailable.")
    try:
        return await recommend(model, payload.scheme_code, payload.monthly_amount, payload.investment_month)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="NAV history is temporarily unavailable for this scheme.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/market-signal")
async def market_signal(
    refresh: bool = Query(False, description="Pass true to bypass the TTL cache and fetch fresh data from yfinance."),
    user: dict = Depends(get_current_user),
):
    """Current Smart SIP regime signal (Undervalued/Fair/Overvalued) from the
    trained classifier, independent of generating a plan — used for the
    live badge in the SIP Planner UI.

    Results are cached for 15 minutes by default. Pass ?refresh=true to
    force a fresh fetch from yfinance immediately."""
    signal = await get_market_signal(force_refresh=refresh)
    if signal is None:
        raise HTTPException(
            status_code=503,
            detail="Market regime model isn't available yet — run scripts/train_sip_regime_model.py, "
                   "or live price data couldn't be fetched.",
        )
    return signal


@router.post("/plan", response_model=SIPPlanOut, status_code=201)
async def create_sip_plan(payload: SIPGoalIn, user: dict = Depends(get_current_user)):
    db = get_db()
    risk_appetite = user.get("risk_appetite", "moderate")

    signal = await get_market_signal() if payload.dynamic else None

    result = generate_allocation(
        monthly_amount=payload.monthly_amount,
        duration_years=payload.duration_years,
        risk_appetite=risk_appetite,
        expected_annual_return_override=payload.expected_annual_return_pct,
        market_signal=signal,
    )

    doc = {
        "user_id": str(user["_id"]),
        "goal_name": payload.goal_name,
        "monthly_amount": payload.monthly_amount,
        "duration_years": payload.duration_years,
        "risk_appetite": risk_appetite,
        "allocations": result["allocations"],
        "projected_corpus": result["projected_corpus"],
        "projected_invested": result["projected_invested"],
        "assumed_annual_return_pct": result["assumed_annual_return_pct"],
        "market_regime": result["market_regime"],
        "market_regime_explanation": result["market_regime_explanation"],
    }
    try:
        insert_result = await db.sip_plans.insert_one(doc)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="SIP plan storage is unavailable. Check the MongoDB connection and retry.") from exc
    doc["id"] = str(insert_result.inserted_id)
    return SIPPlanOut(**doc)


@router.get("/plans", response_model=list[SIPPlanOut])
async def list_sip_plans(user: dict = Depends(get_current_user)):
    db = get_db()
    try:
        cursor = db.sip_plans.find({"user_id": str(user["_id"])})
        plans = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            plans.append(SIPPlanOut(**doc))
        return plans
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Saved SIP plans are unavailable. Check the MongoDB connection and retry.") from exc


@router.delete("/plans/{plan_id}", status_code=204)
async def delete_sip_plan(plan_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    try:
        object_id = ObjectId(plan_id)
    except (InvalidId, TypeError):
        raise HTTPException(status_code=404, detail="SIP plan not found.")
    try:
        result = await db.sip_plans.delete_one({"_id": object_id, "user_id": str(user["_id"])})
    except Exception as exc:
        raise HTTPException(status_code=503, detail="SIP plan storage is unavailable. Check the MongoDB connection and retry.") from exc
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="SIP plan not found.")
