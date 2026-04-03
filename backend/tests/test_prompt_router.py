import pytest

from app.models.prompt import PromptTemplate, PromptVersion
from app.prompts.prompt_router import resolve_prompt_for_role
from app.prompts.role_profiles import (
    DEFAULT_ROLE_PROFILE,
    FINANCIAL_DATA_ENGINEER,
    FINANCIAL_RESEARCHER,
)


@pytest.mark.asyncio
async def test_resolve_prompt_for_role_uses_active_role_template(session):
    template = PromptTemplate(
        name="researcher-system-prompt",
        task_type=FINANCIAL_RESEARCHER,
        description="Researcher prompt",
    )
    session.add(template)
    await session.commit()
    await session.refresh(template)

    version = PromptVersion(
        template_id=template.id,
        version=1,
        content="Researcher prompt v1",
        is_active=True,
    )
    session.add(version)
    await session.commit()
    await session.refresh(version)

    resolution = await resolve_prompt_for_role(session, FINANCIAL_RESEARCHER)

    assert resolution.role_profile == FINANCIAL_RESEARCHER
    assert resolution.prompt_version_id == version.id
    assert resolution.system_prompt == "Researcher prompt v1"


@pytest.mark.asyncio
async def test_resolve_prompt_for_role_falls_back_to_default_role_prompt(session):
    resolution = await resolve_prompt_for_role(session, "unknown_role")

    assert resolution.role_profile == DEFAULT_ROLE_PROFILE
    assert resolution.prompt_version_id is None
    assert "financial researchers" in resolution.system_prompt


@pytest.mark.asyncio
async def test_resolve_prompt_for_role_supports_engineer_default_prompt(session):
    resolution = await resolve_prompt_for_role(session, FINANCIAL_DATA_ENGINEER)

    assert resolution.role_profile == FINANCIAL_DATA_ENGINEER
    assert resolution.prompt_version_id is None
    assert "financial data engineers" in resolution.system_prompt
