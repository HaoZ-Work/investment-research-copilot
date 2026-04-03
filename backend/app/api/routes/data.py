from typing import List
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.demo_price import DemoPrice, DemoPriceRead

router = APIRouter()


@router.get("/prices", response_model=List[DemoPriceRead])
async def get_prices(
    ticker: str = Query(..., description="Ticker symbol, e.g. MSFT"),
    days: int = Query(30, ge=1, le=365, description="Number of past days"),
    session: AsyncSession = Depends(get_session),
):
    since = date.today() - timedelta(days=days)
    result = await session.execute(
        select(DemoPrice)
        .where(DemoPrice.ticker == ticker.upper(), DemoPrice.date >= since)
        .order_by(DemoPrice.date)
    )
    return result.scalars().all()


@router.get("/tickers", response_model=List[str])
async def list_tickers(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(DemoPrice.ticker).distinct())
    return [row[0] for row in result.all()]
