from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from app.models.requests import LessonRequest, SequenceRequest
from app.models.responses import LessonResponse
from app.dependencies import get_authenticated_user, get_current_user
from app.utils.logging import get_logger

# ✅ Import your new skill selector & block generator
from app.core.generation.skill_selector import build_skill_sequence
from app.core.generation.block_generator import block_generator
from app.models.lesson import GenerationContext

logger = get_logger(__name__)

router = APIRouter(prefix="/lessons", tags=["lessons"])


@router.post("/generatePlan", response_model=LessonResponse)
async def generate_lesson_plan(
    request: LessonRequest,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Generate an AI lesson plan using your custom skill sequence logic:
    - Picks preferred blocks (MapIt, SayIt, BuildIt)
    - Uses color-based skills based on difficulty
    - Calls OpenAI via block_generator
    """
    try:
        logger.info(
            "Lesson generation request received",
            user_id=current_user,
            topic=request.topic,
            grade=request.grade,
            subject=request.subject
        )

        # ✅ 1️⃣ Use provided step_count or default
        step_count = request.step_count or 3

        # ✅ 2️⃣ Select skills sequence with your new function
        skills = build_skill_sequence(request.difficulty, step_count)

        # ✅ 3️⃣ Build your generation context for prompt templates
        context = GenerationContext(
            grade=request.grade,
            subject=request.subject,
            topic=request.topic,
            curriculum=request.curriculum,
            difficulty=request.difficulty
        )

        # ✅ 4️⃣ Call the new GPT-based block generator
        blocks = await block_generator.generate_multiple_blocks(skills, context)

        # ✅ 5️⃣ Build LessonResponse to match your API contract
        lesson_response = LessonResponse(
            lesson_id="lesson_" + request.topic.replace(" ", "_"),
            blocks=blocks,
            difficulty=request.difficulty,
            grade=request.grade,
            subject=request.subject,
            metadata={
                "estimated_duration": f"{len(blocks) * 20} minutes",
                "skills_used": [skill.name for skill in skills]
            }
        )

        logger.info(
            "Lesson generated successfully",
            lesson_id=lesson_response.lesson_id,
            blocks_count=len(lesson_response.blocks)
        )

        return lesson_response

    except Exception as e:
        logger.error("Failed to generate lesson plan", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to generate lesson plan")
