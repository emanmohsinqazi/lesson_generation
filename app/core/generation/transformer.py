import logging
from app.core.rag.s3_utils import get_skill_card_signed_url 
from datetime import datetime
logger = logging.getLogger(__name__)

def transform_llm_output_to_lesson_response(llm_output: dict, request: dict) -> dict:
    blocks = []
    matching_by_step = llm_output.get("matching_scaffolds_by_step", {})

    for i, step in enumerate(llm_output.get("lesson_plan", []), start=1):
        step_key = str(i)
        matched_scaffolds = matching_by_step.get(step_key, [])

        resources = []
        for scaffold in matched_scaffolds:
            try:
                resources.append({
                    "type": scaffold.get("content_type", "Document"),
                    "name": scaffold.get("file_name", "Untitled Resource"),
                    "url": scaffold.get("file_path", ""),
                    "file_name": scaffold.get("file_name"),
                    "file_path": scaffold.get("file_path"),
                    "scaffold_type": scaffold.get("scaffold_type"),
                    "content": scaffold.get("content", ""),
                })
            except Exception as e:
                logger.warning(f"Error extracting scaffold resource for step {i}: {e}")

        
        skill_name = step.get("skill", "Unknown Skill")
        color = step.get("color", "Green")
        
        icon_url = get_skill_card_signed_url(color, skill_name)

        blocks.append({
            "id": f"step_{i}",
            "type": step.get("block", "SayIt"),
            "title": step.get("learning_objective", f"Step {i}"),
            "description": step.get("activity_focus", ""),
            "steps": [step.get("learning_objective", "")],
            "skill": {
                "name": skill_name,
                "color": color,
                "icon_url": icon_url,
                "category": str(step.get("color_level", "Getting Started"))
            },
            "supporting_question": "What makes this step important?",
            "complexity_level": str(step.get("complexity_level", "Getting Started")),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "teacher_instructions": step.get("teacher_instructions", []),
            "media": [],
            "sentence_starters": [],
            "materials": [],
            "target_words": [],
            "criteria": [],
            "resources": resources,
            "interaction_type": None,
            "follow_up_questions": [],
            "success_indicators": []
        })

    skills_used = list({
        step.get("skill", "Unknown Skill")
        for step in llm_output.get("lesson_plan", [])
        if step.get("skill")
    })

    return {
        "topic": request.get("topic", "Unknown Topic"),
        "grade": request.get("grade", "Unknown Grade"),
        "subject": request.get("subject", "Unknown Subject"),
        "curriculum": request.get("curriculum", "Unknown Curriculum"),
        "difficulty": request.get("difficulty", 0.5),
        "blocks": blocks,
        "metadata": {
            "skills_used": skills_used,
            "cognitive_progression": llm_output.get("lesson_metadata", {}).get("cognitive_progression", []),
            "estimated_duration": f"{llm_output.get('lesson_metadata', {}).get('total_estimated_time', 0)} minutes",
            "difficulty_level": llm_output.get("lesson_metadata", {}).get("difficulty_assessment", "Unknown"),
            "scaffolding_summary": None,
            "time_breakdown": None,
            "adaptations_made": None
        },
        "generated_at": datetime.utcnow().isoformat(),
        "scaffolds": [],
        "scaffold_resources": []
    }