from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_current_user
from app.db.postgres import get_pg_db
from app.models.fund import Fund
from app.schemas.fund import FundOut, OverlapSummary
from app.services.overlap import compute_overlap

router = APIRouter(prefix="/api/funds", tags=["funds"])


@router.get("/categories", response_model=list[str])
async def list_categories(
    db: AsyncSession = Depends(get_pg_db),
    user: dict = Depends(get_current_user),
):
    result = await db.execute(select(distinct(Fund.category)).order_by(Fund.category))
    return [row[0] for row in result.all()]


@router.get("", response_model=list[FundOut])
async def list_funds(
    category: str | None = Query(None),
    db: AsyncSession = Depends(get_pg_db),
    user: dict = Depends(get_current_user),
):
    stmt = select(Fund).order_by(Fund.name)
    if category:
        stmt = stmt.where(Fund.category == category)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/overlap", response_model=OverlapSummary)
async def get_overlap(
    fund1_id: int = Query(...),
    fund2_id: int = Query(...),
    db: AsyncSession = Depends(get_pg_db),
    user: dict = Depends(get_current_user),
):
    if fund1_id == fund2_id:
        raise HTTPException(status_code=400, detail="Select two different funds to compare.")

    result = await compute_overlap(db, fund1_id, fund2_id)
    if result is None:
        raise HTTPException(status_code=404, detail="One or both funds were not found.")
    if result["as_of_date"] is None:
        raise HTTPException(status_code=404, detail="No holdings data available for the selected funds yet.")
    return result
