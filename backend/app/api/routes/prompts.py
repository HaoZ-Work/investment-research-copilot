from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.prompt import (
    PromptTemplate, PromptVersion,
    PromptTemplateCreate, PromptVersionCreate,
    PromptTemplateRead, PromptVersionRead,
)

router = APIRouter()


@router.get("", response_model=List[PromptTemplateRead])
async def list_templates(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(PromptTemplate).order_by(PromptTemplate.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=PromptTemplateRead, status_code=201)
async def create_template(body: PromptTemplateCreate, session: AsyncSession = Depends(get_session)):
    template = PromptTemplate(**body.model_dump())
    session.add(template)
    await session.commit()
    await session.refresh(template)
    return template


@router.get("/{template_id}/versions", response_model=List[PromptVersionRead])
async def list_versions(template_id: UUID, session: AsyncSession = Depends(get_session)):
    result = await session.execute(
        select(PromptVersion)
        .where(PromptVersion.template_id == template_id)
        .order_by(PromptVersion.version.desc())
    )
    return result.scalars().all()


@router.post("/{template_id}/versions", response_model=PromptVersionRead, status_code=201)
async def create_version(
    template_id: UUID,
    body: PromptVersionCreate,
    session: AsyncSession = Depends(get_session),
):
    template = await session.get(PromptTemplate, template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    # Get next version number
    result = await session.execute(
        select(PromptVersion)
        .where(PromptVersion.template_id == template_id)
        .order_by(PromptVersion.version.desc())
    )
    existing = result.scalars().first()
    next_version = (existing.version + 1) if existing else 1

    version = PromptVersion(
        template_id=template_id,
        version=next_version,
        content=body.content,
        is_active=False,
    )
    session.add(version)
    await session.commit()
    await session.refresh(version)
    return version


@router.post("/{template_id}/versions/{version_id}/activate", response_model=PromptVersionRead)
async def activate_version(
    template_id: UUID,
    version_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    # Deactivate all versions for this template
    result = await session.execute(
        select(PromptVersion).where(PromptVersion.template_id == template_id)
    )
    for v in result.scalars().all():
        v.is_active = False
        session.add(v)

    # Activate target
    version = await session.get(PromptVersion, version_id)
    if not version or version.template_id != template_id:
        raise HTTPException(status_code=404, detail="Version not found")
    version.is_active = True
    session.add(version)
    await session.commit()
    await session.refresh(version)
    return version
