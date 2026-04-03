from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services import llm_provider

router = APIRouter()


class SelectBody(BaseModel):
    name: str


@router.get("")
def list_providers():
    return llm_provider.list_providers()


@router.post("/select")
def select_provider(body: SelectBody):
    try:
        p = llm_provider.set_active(body.name)
        return {"active": p.name, "model": p.model}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
