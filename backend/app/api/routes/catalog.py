from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session
from app.models.catalog import (
    DatasetCatalogSummaryRead,
    DatasetProfileRead,
)
from app.services.catalog_service import (
    get_dataset_catalog_profile,
    list_dataset_catalog_entries,
)

router = APIRouter()


@router.get("/tables", response_model=list[DatasetCatalogSummaryRead])
async def list_catalog_tables(session: AsyncSession = Depends(get_session)):
    return await list_dataset_catalog_entries(session=session)


@router.get("/tables/{table_name}", response_model=DatasetProfileRead)
async def get_catalog_table(
    table_name: str,
    session: AsyncSession = Depends(get_session),
):
    try:
        profile = await get_dataset_catalog_profile(
            table_name=table_name,
            session=session,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not profile:
        raise HTTPException(status_code=404, detail="Dataset metadata not found")
    return profile


@router.post("/tables/{table_name}/profile", response_model=DatasetProfileRead)
async def run_catalog_profile(
    table_name: str,
    session: AsyncSession = Depends(get_session),
):
    try:
        profile = await get_dataset_catalog_profile(
            table_name=table_name,
            session=session,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not profile:
        raise HTTPException(status_code=404, detail="Dataset metadata not found")
    return profile
