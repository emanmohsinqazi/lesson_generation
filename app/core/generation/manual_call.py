# app/core/generation/manual_call.py

import uuid
import logging
from typing import List, Dict, Any
from app.core.generation.first_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.lesson_generator import generate_unique_lesson_title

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

        # Generate initial lesson structure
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

        # Apply manual step difficulties
        for idx, step in enumerate(initial["steps"]):
            step["difficulty"] = step_difficulties[idx]

        # Prepare skill color list for enrichment
        skill_color_list = [
            {
                "step": step["step"],
                "skill": step["skill"],
                "color": step["color"]
            }
            for step in initial["steps"]
        ]

        # Enrich steps with additional metadata
        enriched = enrich_steps(skill_color_list)

        # Enhance lesson with teacher instructions and detailed content
        enhanced = enhance_lesson_with_teacher_instructions(initial, enriched)

        # Normalize steps to ensure consistent format
        final_steps = _normalize_enhanced_to_lesson_plan(enhanced)
        
        # Generate unique lesson title
        enhanced["lesson_title"] = generate_unique_lesson_title(
            topic=topic, 
            subject=subject, 
            grade=grade, 
            steps=final_steps
        )

        # Ensure keywords are always present
        if "keywords" not in enhanced or not isinstance(enhanced["keywords"], list):
            enhanced["keywords"] = []

        # Set default values if missing
        enhanced.setdefault("topic", topic)
        enhanced.setdefault("subject", subject)
        enhanced.setdefault("grade", grade)
        enhanced.setdefault("curriculum", curriculum)

        # Add generation metadata
        enhanced["generation_info"] = {
            "generation_id": str(uuid.uuid4()),
            "mode": "manual",
            "model_used": "gpt-4o",
            "input_step_difficulties": step_difficulties,
            "program": program,
            "learning_objective": learning_objective,
            "input_parameters": {
                "topic": topic,
                "subject": subject,
                "grade": grade,
                "step_difficulties": step_difficulties,
                "step_count": step_count,
                "available_time": available_time_minutes,
                "curriculum": curriculum,
                "preferred_blocks": preferred_blocks,
                "program": program,
                "learning_objective": learning_objective,
            },
            "lesson_count": 1,
            "step_count": len(final_steps),
        }

        return enhanced

    except Exception as e:
        logger.error(f"Manual lesson generation failed: {e}")
        raise


def _normalize_enhanced_to_lesson_plan(enhanced: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Guarantee we end with enhanced['lesson_plan'] and convert step_definition to a string.
    (This function should match the one in lesson_generator.py)
    """
    src_steps = None
    if isinstance(enhanced.get("lesson_plan"), list) and enhanced["lesson_plan"]:
        src_steps = enhanced["lesson_plan"]
    elif isinstance(enhanced.get("steps"), list) and enhanced["steps"]:
        src_steps = enhanced["steps"]
    else:
        raise ValueError("Enhanced output did not include 'lesson_plan' or 'steps'.")

    normalized_lp: List[Dict[str, Any]] = []
    for s in src_steps:
        sd = s.get("step_definition", "")
        if isinstance(sd, list):
            sd_str = " ".join(str(x) for x in sd).strip()
        else:
            sd_str = str(sd).strip()

        normalized_lp.append({
            **s,
            "step_definition": sd_str,
            "block_type": s.get("block_type") or s.get("block") or "SayIt",
        })

    enhanced["lesson_plan"] = normalized_lp
    enhanced["steps"] = normalized_lp

    return normalized_lp