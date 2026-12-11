from core import run
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.access import external_scenario
from app.api.v1.dependencies import get_current_user
from app.scenarios.onboarding.guides import OnboardingList, OnboardingMeDTO, OnboardingProgressDTO, State

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


class ProgressBody(BaseModel):
    """state = null — сбросить прогресс («пройти снова»)."""
    state: State | None = None


@router.get("", response_model=OnboardingList)
@external_scenario("onboarding.list", core="onboarding.list")
async def onboarding_list(current_user: dict = Depends(get_current_user)):
    return await run("onboarding.list", OnboardingMeDTO(me_id=current_user["user_id"], role=current_user["role"]))


@router.put("/{key}", response_model=OnboardingList)
@external_scenario("onboarding.progress", core="onboarding.progress")
async def onboarding_progress(key: str, body: ProgressBody, current_user: dict = Depends(get_current_user)):
    return await run("onboarding.progress", OnboardingProgressDTO(
        me_id=current_user["user_id"], role=current_user["role"], key=key, state=body.state))
