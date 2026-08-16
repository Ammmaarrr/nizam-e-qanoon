"""Procedural guidance endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db
from app.db import crud
from app.schemas.procedure import ProceduralGuideResponse, ProcedureListResponse

router = APIRouter()


@router.get("/", response_model=ProcedureListResponse)
async def list_procedures(db: AsyncSession = Depends(get_db)):
    """List all available procedural guides."""
    guides = await crud.get_all_procedures(db)
    items = [ProceduralGuideResponse.model_validate(g.__dict__) for g in guides]
    return ProcedureListResponse(procedures=items, total=len(items))


@router.get("/{action_type}", response_model=ProceduralGuideResponse)
async def get_procedure(action_type: str, db: AsyncSession = Depends(get_db)):
    """
    Get step-by-step procedural guide for a specific legal action.

    Available actions:
    - file_fir
    - habeas_corpus
    - divorce_dmma
    - property_transfer
    - succession_certificate
    - consumer_complaint
    - bail_application
    - nikah_registration
    """
    guide = await crud.get_procedure_by_type(db, action_type)
    if not guide:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No procedural guide found for action: {action_type}",
        )
    return ProceduralGuideResponse.model_validate(guide.__dict__)
