from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional

from app.models.responses import LessonResponse
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_regeneration_service import (
    regenerate_existing_lesson,
    get_lesson_regeneration_info
)

router = APIRouter(prefix="/lessons", tags=["lesson-regeneration"])
logger = get_logger(__name__)


@router.post("/{lesson_id}/regenerate", response_model=LessonResponse)
async def regenerate_lesson(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Regenerate an existing lesson with the same parameters but new content.
    
    This endpoint:
    1. Fetches the existing lesson by ID
    2. Extracts the original lesson parameters (topic, grade, step count, etc.)
    3. Uses the existing generation logic to create a completely new lesson
    4. Maintains the same number of steps as the original
    5. Updates the lesson data in the database
    
    Args:
        lesson_id: ID of the lesson to regenerate
        current_user: Current user ID (from auth)
        
    Returns:
        Newly generated lesson with the same parameters as the original
        
    Raises:
        HTTPException: 404 if lesson not found, 403 if unauthorized, 500 for other errors
    """
    try:
        logger.info(f"API: Starting lesson regeneration for lesson_id: {lesson_id}")
        updated_lesson = await regenerate_existing_lesson(lesson_id, current_user)
        
        logger.info(f"API: Successfully regenerated lesson {lesson_id}")
        return updated_lesson
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"API: Error regenerating lesson {lesson_id}: {error_msg}")
        
        
        if "not found" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif "permission" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        elif "no steps" in error_msg.lower() or "corrupted" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to regenerate lesson: {error_msg}"
            )


@router.get("/{lesson_id}/regeneration-info")
async def get_lesson_regeneration_info_endpoint(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Get information about a lesson that would be useful for regeneration.
    This endpoint returns the current lesson's parameters without actually regenerating it.
    
    Args:
        lesson_id: ID of the lesson to get info for
        current_user: Current user ID (from auth)
        
    Returns:
        Dictionary containing lesson parameters and current steps info
        
    Raises:
        HTTPException: 404 if lesson not found, 403 if unauthorized, 500 for other errors
    """
    try:
        logger.info(f"API: Getting regeneration info for lesson_id: {lesson_id}")
        
        
        regeneration_info = await get_lesson_regeneration_info(lesson_id, current_user)
        
        logger.info(f"API: Successfully retrieved regeneration info for lesson {lesson_id}")
        return regeneration_info
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"API: Error getting regeneration info for lesson {lesson_id}: {error_msg}")
        
        
        if "not found" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif "permission" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to get lesson regeneration info"
            )