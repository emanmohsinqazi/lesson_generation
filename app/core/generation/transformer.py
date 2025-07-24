import json
import logging
from datetime import datetime

from app.core.generation.First_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions

from app.core.rag.s3_utils import get_skill_card_signed_url

logger = logging.getLogger(__name__)
import random

from datetime import datetime
import random

def transform_llm_output_to_lesson_response(llm_output: dict, request: dict) -> dict:
    blocks = []
    total_estimated_time = 0

    
    step_difficulties = request.get("step_difficulties")

    
    if not step_difficulties:
        step_difficulties = [
            round(random.uniform(0.3, 0.9), 2)
            for _ in llm_output.get("lesson_plan", [])
        ]

    for i, step in enumerate(llm_output.get("lesson_plan", []), start=1):
        skill_name = step.get("skill", "Unknown Skill")
        color = step.get("color", "Green")
        icon_url = get_skill_card_signed_url(color, skill_name)

        time_minutes = step.get("time_allocated_minutes", 0)
        total_estimated_time += time_minutes

        
        step_difficulty = step_difficulties[i - 1] if i - 1 < len(step_difficulties) else round(random.uniform(0.3, 0.9), 2)

        blocks.append({
            "id": f"step_{i}",
            "type": step.get("block_type", "SayIt"),
            "title": step.get("title", f"Step {i}"),
            "description": step.get("description", ""),
            "step_definition": step.get("step_definition", []),
            "skill": {
                "name": skill_name,
                "color": color,
                "icon_url": icon_url,
                "category": step.get("category", "General")
            },
            "supporting_question": step.get("supporting_question", "Why is this step important?"),
            "complexity_level": step.get("complexity_level", "Getting Started"),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "teacher_instructions": step.get("teacher_instructions", []),
            "time_allocated_minutes": time_minutes,
            "time_rationale": step.get("time_rationale", ""),
            "media": [],
            "difficulty": step_difficulty   
        })

    skills_used = list({
        step.get("skill", "Unknown Skill")
        for step in llm_output.get("lesson_plan", [])
        if step.get("skill")
    })

    return {
        "topic": request.get("topic") or "Unknown Topic",
        "grade": request.get("grade") or "Unknown Grade",
        "subject": request.get("subject") or "Unknown Subject",
        "curriculum": request.get("curriculum") or "Unknown Curriculum",
        "blocks": blocks,
        "metadata": {
            "skills_used": skills_used,
            "cognitive_progression": llm_output.get("lesson_metadata", {}).get("cognitive_progression", []),
            "estimated_duration": f"{total_estimated_time} minutes",
            "difficulty_level": llm_output.get("lesson_metadata", {}).get("difficulty_assessment", "Unknown"),
            "scaffolding_summary": None,
            "time_breakdown": None,
            "adaptations_made": None
        },
        "generated_at": datetime.utcnow().isoformat(),
        "scaffolds": [],
        "scaffold_resources": []
    }



def main():
    lesson_data = generate_initial_lesson()

    
    skill_color_list = []
    for step in lesson_data["steps"]:
        skill_color_list.append({
            "step": step["step"],
            "skill": step["skill"],
            "color": step["color"]
        })

    enrichment_data = enrich_steps(skill_color_list)

  
    enhanced_lesson = enhance_lesson_with_teacher_instructions(
        lesson_data,
        enrichment_data
    )

    request_meta = {
        "topic": lesson_data.get("topic"),
        "grade": lesson_data.get("grade"),
        "subject": lesson_data.get("subject"),
        "curriculum": lesson_data.get("curriculum"),
        "difficulty": lesson_data.get("difficulty")
    }

    final_lesson = transform_llm_output_to_lesson_response(enhanced_lesson, request_meta)

    print(json.dumps(final_lesson, indent=2))


if __name__ == "__main__":
    main()