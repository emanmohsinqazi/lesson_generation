from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
import re

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_service import lesson_service
from app.core.generation.lesson_validators import lesson_validator, LessonValidationError

router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)


def extract_year_from_grade(grade: str) -> Optional[int]:
    """
    Extract year/grade number from grade string.
    Examples: 'Year 1', 'Grade 5', 'Year 7', 'Grade 10'
    """
    match = re.search(r'(\d+)', grade)
    if match:
        return int(match.group(1))
    return None


def calculate_step_count(grade: str) -> int:
    """
    Auto-generate step count based on year/grade group.
    
    Rules:
    - Years 1-2 (ages 5-7): 2 steps
    - Years 3-4 (ages 7-9): 2-3 steps (default to 3)
    - Years 5-6 (ages 9-11): 3 steps
    - Years 7+ (ages 11+): 3-4 steps (default to 4)
    """
    year = extract_year_from_grade(grade)
    
    if year is None:
        logger.warning(f"Could not extract year from grade '{grade}', defaulting to 3 steps")
        return 3
    
    if year <= 2:
        return 2
    elif year <= 4:
        return 3
    elif year <= 6:
        return 3
    else:  # year >= 7
        return 4


def get_keyword_complexity_level(grade: str) -> str:
    """
    Determine keyword complexity level based on year/grade group.
    
    Complexity scales:
    - Years 1-2: Simple, concrete words
    - Years 3-6: Intermediate vocabulary
    - Years 7+: Subject-specific terminology
    """
    year = extract_year_from_grade(grade)
    
    if year is None:
        logger.warning(f"Could not extract year from grade '{grade}', defaulting to intermediate complexity")
        return "intermediate"
    
    if year <= 2:
        return "simple"
    elif year <= 6:
        return "intermediate"
    else:  # year >= 7
        return "advanced"


@router.post("/generatePlan", response_model=List[LessonResponse])
async def generate_lesson_plan_route(
    request: LessonRequest,
    current_user: str = Depends(get_current_user)
):
    """Generate lesson plans based on the provided request"""
    try:
        
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication failed or token is missing")
        
        # Auto-generate step_count if not provided or set to default
        if request.step_count == 3:  # Default value from model
            auto_step_count = calculate_step_count(request.grade)
            request.step_count = auto_step_count
            logger.info(f"Auto-generated step_count: {auto_step_count} for grade: {request.grade}")
        
        # Validate the lesson request
        lesson_validator.validate_lesson_request(request)
        
        # Check for existing lessons on the same topic
        if await lesson_service.check_existing_lesson(str(current_user), request.topic):
            raise HTTPException(
                status_code=400,
                detail=f"You've already generated lessons on '{request.topic.strip()}'. Please choose a new topic."
            )
        
        # Generate lesson plans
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