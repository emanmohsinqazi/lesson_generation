# app/core/generation/manual_call.py

import uuid
import logging
from typing import List, Dict, Any

from app.config import settings
from app.core.generation.First_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions

logger = logging.getLogger(__name__)

async def generate_manual_lesson_plan(
    topic: str,
    subject: str,
    grade: str,
    step_difficulties: List[float],
    step_count: int,
    curriculum: str,
    preferred_blocks: List[str],
    available_time_minutes: int,
    program: str,                           
    learning_objective: str = ""            
) -> Dict[str, Any]:
    """
    Manual lesson plan generation using user-provided step difficulties.
    """
    try:
        if not step_difficulties or len(step_difficulties) != step_count:
            raise ValueError("You must provide one difficulty value for each step.")

        average_difficulty = sum(step_difficulties) / step_count

       
        initial = generate_initial_lesson(
            topic=topic,
            subject=subject,
            grade=grade,
            difficulty=average_difficulty,
            step_count=step_count,
            available_time_minutes=available_time_minutes,
            curriculum=curriculum,
            preferred_blocks=preferred_blocks,
            program=program                      
        )

        
        for idx, step in enumerate(initial["steps"]):
            step["difficulty"] = step_difficulties[idx]

        
        skill_color_list = [
            {
                "step": step["step"],
                "skill": step["skill"],
                "color": step["color"]
            }
            for step in initial["steps"]
        ]

        enriched = enrich_steps(skill_color_list)

        
        enhanced = enhance_lesson_with_teacher_instructions(initial, enriched)

        
        enhanced["generation_info"] = {
            "generation_id": str(uuid.uuid4()),
            "mode": "manual",
            "input_step_difficulties": step_difficulties,
            "program": program,
            "learning_objective": learning_objective  # optional
        }

        return enhanced

    except Exception as e:
        logger.error(f"Manual lesson generation failed: {e}")
        raise
