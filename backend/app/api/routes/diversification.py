from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user
from app.api.routes.portfolio import _enrich_holdings
from app.db.mongodb import get_db
from app.services.diversification import compute_diversification_score
from app.services.ml_diversification import analyze_correlation_clusters

router = APIRouter(prefix="/api/diversification", tags=["diversification"])


@router.get("/{portfolio_id}")
async def analyze_portfolio(portfolio_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await db.portfolios.find_one({"_id": ObjectId(portfolio_id), "user_id": str(user["_id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    enriched, _, _ = await _enrich_holdings(doc.get("holdings", []))
    analysis = compute_diversification_score(enriched)
    return analysis


@router.get("/{portfolio_id}/clusters")
async def analyze_portfolio_clusters(portfolio_id: str, user: dict = Depends(get_current_user)):
    """
    ML-based diversification analysis: clusters holdings by actual price
    correlation (rather than declared sector/asset-class labels) and flags
    'hidden overlap' between holdings that look diversified on paper but
    move together in the market.
    """
    db = get_db()
    doc = await db.portfolios.find_one({"_id": ObjectId(portfolio_id), "user_id": str(user["_id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Portfolio not found.")

    enriched, _, _ = await _enrich_holdings(doc.get("holdings", []))
    analysis = await analyze_correlation_clusters(enriched)
    return analysis
