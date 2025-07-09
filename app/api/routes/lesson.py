from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan, transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.models.lesson import LessonPlan
from typing import List, Optional
import time

router = APIRouter(prefix="/lessons", tags=["lessons"])

logger = get_logger(__name__)


async def _save_adaptive_lesson_plan(
    lesson_id: str, request: LessonRequest, blocks: List[LessonBlock], metadata: LessonMetadata, user_id: str
):
    lesson_plan = LessonPlan(
        id=lesson_id,
        user_id=user_id,
        title=f"{request.topic} - {request.grade} {request.subject} (Time-Aware)",
        topic=request.topic,
        grade=request.grade,
        subject=request.subject,
        curriculum=request.curriculum,
        difficulty=request.difficulty,
        blocks=[block for block in blocks],
        metadata={**metadata, "generation_type": "time_aware"},
    )
    await storage_service.save_lesson(lesson_plan)
    
@router.post("/generatePlan", response_model=LessonResponse)
async def generate_lesson_plan_route(
    request: LessonRequest,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Generate a basic AI-powered lesson plan with scaffolded resources.
    
    Features:
    - OpenAI-generated learning steps with structured objectives
    - Skill and complexity-aware design
    - Pinecone-based matching of scaffolded PDF resources
    - Metadata included in response
    """
    try:
        logger.info(
            "Lesson generation request received",
            user_id=current_user,
            topic=request.topic,
            grade=request.grade,
            subject=request.subject,
            time=request.available_time_minutes,
            preferred_blocks=request.preferred_blocks,
            curriculum=request.curriculum
        )

        # Generate lesson structure from LLM
        result = await generate_lesson_plan(
            topic=request.topic,
            subject=request.subject,
            grade=request.grade,
            difficulty=request.difficulty,
            step_count=request.step_count,
            available_time_minutes=request.available_time_minutes,
            curriculum=request.curriculum,
            preferred_blocks_input=",".join(request.preferred_blocks),
            prefer_variety=request.prefer_variety,
            time_flexibility=request.time_flexibility
        )

        if not result:
            raise HTTPException(status_code=500, detail="Lesson generation failed")

        # Transform to structured API model
        response = transform_llm_output_to_lesson_response(result, request.dict())
        lesson_id = str(int(time.time() * 1000))
        response['lesson_id']=lesson_id
        logger.info("Lesson generation successful", lesson_id=lesson_id, user_id=current_user)
        await _save_adaptive_lesson_plan(
                    lesson_id, request, response["blocks"], response["metadata"], request.user_id
                )
        return response

    except Exception as e:
        logger.error("Error during lesson generation", error=str(e))
        raise HTTPException(status_code=500, detail="Lesson generation error")
