
# from fastapi import APIRouter, Depends, HTTPException
# from typing import Optional, List
# from app.models.requests import LessonRequest
# from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
# from app.dependencies import get_current_user
# from app.utils.logging import get_logger
# from app.core.generation.lesson_generator import generate_lesson_plan
# from app.core.generation.transformer import transform_llm_output_to_lesson_response
# from app.services.storage_service import storage_service
# from app.models.lesson import LessonPlan
# from uuid import uuid4

# router = APIRouter(prefix="/lessons", tags=["lessons"])
# logger = get_logger(__name__)


# async def _save_adaptive_lesson_plan(
#     lesson_id: str,
#     request: LessonRequest,
#     blocks: List[LessonBlock],
#     metadata: LessonMetadata,
#     user_id: str
# ):
#     lesson_plan = LessonPlan(
#         id=lesson_id,
#         user_id=user_id,
#         title=f"{request.topic} - {request.grade} {request.subject}",
#         topic=request.topic,
#         grade=request.grade,
#         subject=request.subject,
#         curriculum=request.curriculum,
#         difficulty=request.difficulty,
#         blocks=[block for block in blocks],
#         metadata={**metadata, "generation_type": "time_aware"},
#     )
#     await storage_service.save_lesson(lesson_plan)


# @router.post("/generatePlan", response_model=LessonResponse)
# async def generate_lesson_plan_route(
#     request: LessonRequest,
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     """
#     Generate a basic AI-powered lesson plan with scaffolded resources.
    
#     Features:
#     - OpenAI-generated learning steps with structured objectives
#     - Skill and complexity-aware design
#     - Pinecone-based matching of scaffolded PDF resources
#     - Metadata included in response
#     """
#     try:
#         #  Step count check (early validation)
#         if request.step_count > 6:
#             raise HTTPException(
#                 status_code=400,
#                 detail="Maximum allowed steps is 6"
#             )

#         logger.info(
#             "Lesson generation request received",
#             user_id=current_user,
#             topic=request.topic,
#             grade=request.grade,
#             subject=request.subject,
#             time=request.available_time_minutes,
#             preferred_blocks=request.preferred_blocks,
#             curriculum=request.curriculum
#         )

#         # Generate lesson structure from LLM
#         result = await generate_lesson_plan(
#             topic=request.topic,
#             subject=request.subject,
#             grade=request.grade,
#             difficulty=request.difficulty,
#             step_count=request.step_count,
#             available_time_minutes=request.available_time_minutes,
#             curriculum=request.curriculum,
#             preferred_blocks=",".join(request.preferred_blocks),
#         )

#         if not result:
#             raise HTTPException(status_code=500, detail="Lesson generation failed")

#         # Transform to structured API model
#         response = transform_llm_output_to_lesson_response(result, request.dict())
#         lesson_id = str(uuid4())
#         response['lesson_id'] = lesson_id

#         logger.info("Lesson generation successful", lesson_id=lesson_id, user_id=current_user)

#         await _save_adaptive_lesson_plan(
#             lesson_id, request, response["blocks"], response["metadata"], request.user_id
#         )

#         return response

#     except HTTPException:
#         raise  # re-raise known HTTP errors

#     except Exception as e:
#         logger.error("Error during lesson generation", error=str(e))
#         raise HTTPException(status_code=500, detail="Lesson generation error")
from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
from uuid import uuid4

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.models.lesson import LessonPlan

router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)


async def _save_adaptive_lesson_plan(
    lesson_id: str,
    request: LessonRequest,
    blocks: List[LessonBlock],
    metadata: LessonMetadata,
    user_id: str
):
    lesson_plan = LessonPlan(
        id=lesson_id,
        user_id=user_id,
        title=f"{request.topic} - {request.grade} {request.subject}",
        topic=request.topic,
        grade=request.grade,
        subject=request.subject,
        curriculum=request.curriculum,
        difficulty=request.difficulty,
        blocks=blocks,
        metadata={**metadata, "generation_type": "time_aware"},
    )
    await storage_service.save_lesson(lesson_plan)


@router.post("/generatePlan", response_model=List[LessonResponse])
async def generate_lesson_plan_route(
    request: LessonRequest,
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        if request.lesson_generation_count > 5:
            raise HTTPException(status_code=400, detail="Maximum allowed lessons is 5")
        if request.step_count > 6:
            raise HTTPException(status_code=400, detail="Maximum allowed steps is 6")

        logger.info(
            "Lesson generation request received",
            user_id=current_user,
            topic=request.topic,
            grade=request.grade,
            subject=request.subject,
            time=request.available_time_minutes,
            preferred_blocks=request.preferred_blocks,
            curriculum=request.curriculum,
            lesson_count=request.lesson_generation_count
        )

        all_responses = []

        for _ in range(request.lesson_generation_count):
            result = await generate_lesson_plan(
                topic=request.topic,
                subject=request.subject,
                grade=request.grade,
                difficulty=request.difficulty,
                step_count=request.step_count,
                available_time_minutes=request.available_time_minutes,
                curriculum=request.curriculum,
                preferred_blocks=",".join(request.preferred_blocks),
            )

            if not result:
                raise HTTPException(status_code=500, detail="Lesson generation failed")

            response = transform_llm_output_to_lesson_response(result, request.dict())
            lesson_id = str(uuid4())
            response["lesson_id"] = lesson_id

            logger.info("Lesson generation successful", lesson_id=lesson_id, user_id=current_user)

            await _save_adaptive_lesson_plan(
                lesson_id, request, response["blocks"], response["metadata"], current_user
            )

            all_responses.append(LessonResponse(
                lesson_id=lesson_id,
                topic=request.topic,
                subject=request.subject,
                grade=request.grade,
                curriculum=request.curriculum,
                difficulty=request.difficulty,
                blocks=response["blocks"],
                metadata=response["metadata"]
            ))

        return all_responses

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error during lesson generation", error=str(e))
        raise HTTPException(status_code=500, detail="Lesson generation error")

@router.get("/all", response_model=List[LessonResponse])
async def get_all_lessons_for_user(
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        lessons = await storage_service.get_user_lessons(current_user)
        return [
            LessonResponse(
                lesson_id=lesson.id,
                topic=lesson.topic,
                subject=lesson.subject,
                grade=lesson.grade,
                curriculum=lesson.curriculum,
                difficulty=lesson.difficulty,
                blocks=lesson.blocks,
                metadata=lesson.metadata
            )
            for lesson in lessons
        ]
    except Exception as e:
        logger.error("Error retrieving lessons", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve lessons")
