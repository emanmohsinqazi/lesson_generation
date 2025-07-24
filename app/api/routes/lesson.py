from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
from uuid import uuid4
import uuid
import random
import json
from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.models.lesson import LessonPlan
from app.core.generation.manual_call import generate_manual_lesson_plan

import random
router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)




# @router.post("/generatePlan", response_model=List[LessonResponse])
# async def generate_lesson_plan_route(
#     request: LessonRequest,
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     try:
#         if request.lesson_generation_count > 5:
#             raise HTTPException(status_code=400, detail="Maximum allowed lessons is 5")
#         if request.step_count > 6:
#             raise HTTPException(status_code=400, detail="Maximum allowed steps is 6")

#         logger.info(
#             "Lesson generation request received",
#             extra={
#                 "user_id": current_user,
#                 "topic": request.topic,
#                 "grade": request.grade,
#                 "subject": request.subject,
#                 "time": request.available_time_minutes,
#                 "preferred_blocks": request.preferred_blocks,
#                 "curriculum": request.curriculum,
#                 "lesson_count": request.lesson_generation_count,
#                 "complexity_mode": request.complexity_mode
#             }
#         )

#         all_responses = []

#         for i in range(request.lesson_generation_count):
#             unique_topic = f"{request.topic} (Focus {i+1})"

#             if request.complexity_mode == "manual":
                
#                 difficulty = request.difficulty

#                 result =await generate_manual_lesson(
#                     topic=unique_topic,
#                     subject=request.subject,
#                     grade=request.grade,
#                     difficulty=difficulty,
#                     step_count=request.step_count,
#                     curriculum=request.curriculum,
#                     preferred_blocks=",".join(request.preferred_blocks),
#                     manual_complexities=request.manual_complexities,
#                     available_time_minutes=request.available_time_minutes
#                 )
#             else:
                
#                 difficulty = round(random.uniform(0, 1), 2)

#                 result = await generate_lesson_plan(
#                     topic=unique_topic,
#                     subject=request.subject,
#                     grade=request.grade,
#                     difficulty=difficulty,  
#                     step_count=request.step_count,
#                     curriculum=request.curriculum,
#                     preferred_blocks=",".join(request.preferred_blocks),
#                     available_time_minutes=request.available_time_minutes
#                 )

#                 if isinstance(result, str):
#                     result = json.loads(result)

                
#                 result = transform_llm_output_to_lesson_response(result, {
#                     **request.dict(),
#                     "difficulty": difficulty
#                 })

#             if not result or not result.get("blocks"):
#                 raise HTTPException(status_code=500, detail="Lesson generation failed")

#             lesson_id = str(uuid4())

#             logger.info("Lesson generation successful", extra={"lesson_id": lesson_id, "user_id": current_user})

#             await _save_adaptive_lesson_plan(
#                 lesson_id, request, result["blocks"], result["metadata"], current_user
#             )

#             all_responses.append(LessonResponse(
#                 lesson_id=lesson_id,
#                 topic=unique_topic,
#                 subject=request.subject,
#                 grade=request.grade,
#                 curriculum=request.curriculum,
#                 difficulty=difficulty,   
#                 blocks=result["blocks"],
#                 metadata=result["metadata"]
#             ))

#         return all_responses

#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error("Error during lesson generation", extra={"error": str(e)})
#         raise HTTPException(status_code=500, detail="Lesson generation error")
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
            extra={
                "user_id": current_user,
                "topic": request.topic,
                "grade": request.grade,
                "subject": request.subject,
                "time": request.available_time_minutes,
                "preferred_blocks": request.preferred_blocks,
                "curriculum": request.curriculum,
                "lesson_count": request.lesson_generation_count,
                "complexity_mode": request.complexity_mode
            }
        )

        all_responses = []

        for i in range(request.lesson_generation_count):
            unique_topic = f"{request.topic} (Focus {i + 1})"

            if request.complexity_mode == "manual":
                if not request.step_difficulties or len(request.step_difficulties) < request.lesson_generation_count:
                    raise HTTPException(status_code=400, detail="Provide step_difficulties for each lesson")

                step_difficulties = request.step_difficulties[i]

                if len(step_difficulties) != request.step_count:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Step difficulties count must match step_count ({request.step_count})"
                    )

                avg_difficulty = round(sum(step_difficulties) / len(step_difficulties), 2)

                result = await generate_manual_lesson_plan(
                    topic=unique_topic,
                    subject=request.subject,
                    curriculum=request.curriculum,
                    grade=request.grade,
                    available_time_minutes=request.available_time_minutes,
                    step_count=request.step_count,
                    preferred_blocks=",".join(request.preferred_blocks),
                    step_difficulties=step_difficulties
                )

                if isinstance(result, str):
                    result = json.loads(result)

                result = transform_llm_output_to_lesson_response(result, {
                    **request.dict(),
                    "difficulty": avg_difficulty,
                    "step_difficulties": step_difficulties
                })

                difficulty = avg_difficulty

            else:
                
                step_difficulties = [
                    round(random.uniform(0, 1), 2) for _ in range(request.step_count)
                ]

                avg_difficulty = round(sum(step_difficulties) / len(step_difficulties), 2)

                result = await generate_lesson_plan(
                    topic=unique_topic,
                    subject=request.subject,
                    grade=request.grade,
                    difficulty=avg_difficulty,  
                    step_count=request.step_count,
                    curriculum=request.curriculum,
                    preferred_blocks=",".join(request.preferred_blocks),
                    available_time_minutes=request.available_time_minutes
                )

                if isinstance(result, str):
                    result = json.loads(result)

                result = transform_llm_output_to_lesson_response(result, {
                    **request.dict(),
                    "difficulty": avg_difficulty,
                    "step_difficulties": step_difficulties
                })

                difficulty = avg_difficulty

            if not result or not result.get("blocks"):
                raise HTTPException(status_code=500, detail="Lesson generation failed")

            lesson_id = str(uuid4())

            logger.info(
                "Lesson generation successful",
                extra={"lesson_id": lesson_id, "user_id": current_user}
            )

            await _save_adaptive_lesson_plan(
                lesson_id, request, result["blocks"], result["metadata"], current_user
            )

            all_responses.append(LessonResponse(
                lesson_id=lesson_id,
                topic=unique_topic,
                subject=request.subject,
                grade=request.grade,
                curriculum=request.curriculum,
                difficulty=difficulty,  
                blocks=result["blocks"],
                metadata=result["metadata"]
            ))

        return all_responses

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error during lesson generation", extra={"error": str(e)})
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
        logger.error("Error retrieving lessons", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail="Failed to retrieve lessons")