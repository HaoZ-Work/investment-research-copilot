from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.prompt import PROMPT_KIND_ROLE, PromptTemplate, PromptVersion
from app.prompts.role_profiles import DEFAULT_SYSTEM_PROMPTS, normalize_role_profile


@dataclass(frozen=True)
class PromptResolution:
    role_profile: str
    prompt_version_id: UUID | None
    system_prompt: str


async def resolve_prompt_for_role(
    session: AsyncSession,
    role_profile: str | None,
) -> PromptResolution:
    normalized_role = normalize_role_profile(role_profile)

    result = await session.execute(
        select(PromptVersion)
        .join(PromptTemplate, PromptVersion.template_id == PromptTemplate.id)
        .where(
            PromptTemplate.prompt_kind == PROMPT_KIND_ROLE,
            PromptTemplate.task_type == normalized_role,
            PromptVersion.is_active,
        )
        .order_by(PromptVersion.created_at.desc())
        .limit(1)
    )
    active_version = result.scalars().first()

    if active_version:
        return PromptResolution(
            role_profile=normalized_role,
            prompt_version_id=active_version.id,
            system_prompt=active_version.content,
        )

    return PromptResolution(
        role_profile=normalized_role,
        prompt_version_id=None,
        system_prompt=DEFAULT_SYSTEM_PROMPTS[normalized_role],
    )
