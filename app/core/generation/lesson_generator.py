import json
import uuid
import os
import logging
from typing import Optional, Dict, Any, List

from openai import OpenAI

from app.core.generation.First_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions

from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


async def generate_lesson_plan(
    topic: str,
    subject: str,
    grade: int,
    difficulty: float,
    step_count: int,
    available_time_minutes: int,
    curriculum: str = "General",
    preferred_blocks: List[str] = None  
) -> Optional[Dict[str, Any]]:
    """
    Integrated lesson generation:
    1) Base lesson -> 2) Enrich -> 3) Enhance
    """

    try:
        if preferred_blocks is None:
            preferred_blocks = ["SayIt", "MapIt"]  

        
        initial = generate_initial_lesson(
            topic=topic,
            subject=subject,
            grade=grade,
            difficulty=difficulty,
            step_count=step_count,
            available_time_minutes=available_time_minutes,
            curriculum=curriculum,
            preferred_blocks=preferred_blocks 
        )

       
        skill_color_list = []
        for step in initial["steps"]:
            skill_color_list.append({
                "step": step["step"],
                "skill": step["skill"],
                "color": step["color"]
            })

        
        enrichment = enrich_steps(skill_color_list)

        
        enhanced = enhance_lesson_with_teacher_instructions(initial, enrichment)

        
        enhanced["generation_info"] = {
            "generation_id": str(uuid.uuid4()),
            "model_used": "gpt-4o",
            "input_parameters": {
                "topic": topic,
                "subject": subject,
                "grade": grade,
                "difficulty": difficulty,
                "step_count": step_count,
                "available_time": available_time_minutes,
                "curriculum": curriculum,
                "preferred_blocks": preferred_blocks  
            }
        }

        return enhanced

    except Exception as e:
        logger.error(f"Error in lesson generation: {e}")
        return None
