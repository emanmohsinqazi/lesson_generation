from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_service import lesson_service
from app.core.generation.lesson_validators import lesson_validator, LessonValidationError
router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)


@router.post("/generatePlan", response_model=List[LessonResponse])
async def generate_lesson_plan_route(
    request: LessonRequest,
    current_user: str = Depends(get_current_user)
):
    """Generate lesson plans based on the provided request"""
    try:
        
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication failed or token is missing")
        
        
        lesson_validator.validate_lesson_request(request)
        
        
        if await lesson_service.check_existing_lesson(str(current_user), request.topic):
            raise HTTPException(
                status_code=400,
                detail=f"You've already generated lessons on '{request.topic.strip()}'. Please choose a new topic."
            )
        
        
        responses = await lesson_service.generate_multiple_lessons(request, str(current_user))
        
        return responses
        
    except LessonValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error generating lesson plans", extra={"error": str(e), "user_id": str(current_user)})
        raise HTTPException(status_code=500, detail="Failed to generate lesson plans")


@router.get("/{lesson_id}", response_model=LessonResponse)
async def get_lesson_by_id(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    """Retrieve a lesson by its ID"""
    try:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        lesson_response = await lesson_service.get_lesson_by_id(lesson_id, current_user)
        return lesson_response
        
    except Exception as e:
        error_message = str(e)
        if "not found" in error_message.lower():
            raise HTTPException(status_code=404, detail="Lesson not found")
        elif "access denied" in error_message.lower():
            raise HTTPException(status_code=403, detail="Access denied")
        else:
            logger.error("Error retrieving lesson by ID", extra={"lesson_id": lesson_id, "error": error_message})
            raise HTTPException(status_code=500, detail="Failed to retrieve lesson")