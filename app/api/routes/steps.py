from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from uuid import UUID

from app.dependencies import get_current_user
from app.models.responses import LessonResponse
from app.utils.logging import get_logger
from app.core.generation.step_service import (
    remix_step_logic,
    add_step_logic,
)

from pydantic import BaseModel

router = APIRouter(prefix="/steps", tags=["steps"])
logger = get_logger(__name__)


class RemixStepResponse(BaseModel):
    message: str
    lesson: LessonResponse


@router.post("/{lesson_id}/step_regenerate/{step_id}", response_model=RemixStepResponse)
async def regenerate_step(
    lesson_id: str,
    step_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        return await remix_step_logic(lesson_id, step_id, current_user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Step remix failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Step remix failed: {str(e)}")


@router.post("/{lesson_id}/add", response_model=RemixStepResponse)
async def add_step(
    lesson_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        return await add_step_logic(lesson_id, current_user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Add step failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Add step failed: {str(e)}")
