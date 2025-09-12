import json
import logging
from datetime import datetime
import random
from uuid import uuid4
from app.core.generation.first_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.get_resources_url import get_skill_card_url
from app.models.lesson import PDResources
from app.core.generation.key_learning import generate_badge_objectives

logger = logging.getLogger(__name__)


def _as_string_list(maybe_list):
    if maybe_list is None:
        return []
    if isinstance(maybe_list, list):
        out = []
        for item in maybe_list:
            if isinstance(item, dict) and "text" in item:
                out.append(str(item["text"]))
            else:
                out.append(str(item))
        return out
    return [str(maybe_list)]


def _as_single_sentence(maybe_list_or_str) -> str:
    if isinstance(maybe_list_or_str, list):
        parts = []
        for item in maybe_list_or_str:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]).strip())
            else:
                parts.append(str(item).strip())
        return " ".join([p for p in parts if p]).strip()
    return str(maybe_list_or_str).strip()


def transform_llm_output_to_lesson_response(llm_output: dict, request: dict) -> dict:
    blocks = []
    steps = []
    total_estimated_time = 0

    step_difficulties = request.get("step_difficulties") or [
        round(random.uniform(0.3, 0.9), 2) for _ in llm_output.get("lesson_plan", [])
    ]

    lesson_title = llm_output.get("lesson_title") or f"Lesson on {request.get('topic', 'Untitled Topic')}"
    lesson_no = request.get("lesson_no", 1)

    all_keywords = set()

    for i, raw_step in enumerate(llm_output.get("lesson_plan", []), start=1):
        # Defensive wrapping for strings or invalid steps
        if isinstance(raw_step, str):
            step = {
                "title": raw_step,
                "description": "",
                "step_definition": raw_step,
                "step_objective": f"Complete step {i} learning objectives",
                "skill": "General",
                "color": "Green",
                "time_allocated_minutes": 5,
                "teacher_instructions": [],
                "keywords": []
            }
        elif isinstance(raw_step, dict):
            step = raw_step
        else:
            logger.warning(f"Unexpected step type: {type(raw_step)} — skipping")
            continue

        skill_name = step.get("skill", "Unknown Skill")
        color = step.get("color", "Green")
        icon_url = get_skill_card_url(color, skill_name)

        time_minutes = step.get("time_allocated_minutes", 0) or 5
        total_estimated_time += time_minutes

        difficulty = (
            step_difficulties[i - 1]
            if i - 1 < len(step_difficulties)
            else round(random.uniform(0.3, 0.9), 2)
        )

        step_definition_str = _as_single_sentence(step.get("step_definition", ""))
        teacher_instructions_list = _as_string_list(step.get("teacher_instructions"))
        step_objective = step.get("step_objective", f"Complete step {i} learning objectives")

        step_keywords = []
        for kw in step.get("keywords", []):
            if isinstance(kw, dict) and "word" in kw:
                all_keywords.add(kw["word"])
                step_keywords.append(kw["word"])
            elif isinstance(kw, str):
                all_keywords.add(kw)
                step_keywords.append(kw)

        block_payload = {
            "id": f"step_{i}",
            "type": step.get("block_type", "SayIt"),
            "title": step.get("title", f"Step {i}"),
            "description": step.get("description", ""),
            "step_definition": step_definition_str,
            "step_objective": step_objective,
            "skill": {
                "name": skill_name,
                "color": color,
                "icon_url": icon_url,
                "category": step.get("category", "General"),
            },
            "supporting_question": step.get("supporting_question", "Why is this step important?"),
            "complexity_level": step.get("complexity_level", "Getting Started"),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "teacher_instructions": teacher_instructions_list,
            "time_allocated_minutes": time_minutes,
            "time_rationale": step.get("time_rationale", ""),
            "media": step.get("media", []),
            "difficulty": difficulty,
            "step_no": i,
            "keywords": step_keywords,
        }
        blocks.append(block_payload)

        steps.append({
            "title": step.get("title", f"Step {i}"),
            "description": step.get("description", ""),
            "step_definition": step_definition_str,
            "step_objective": step_objective,
            "step_id": str(uuid4()),
            "difficulty": difficulty,
            "type": step.get("block_type", "SayIt"),
            "complexity_level": step.get("complexity_level", "Getting Started"),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "teacher_instructions": teacher_instructions_list,
            "time_allocated_minutes": time_minutes,
            "time_rationale": step.get("time_rationale", ""),
            "skills": [{
                "name": skill_name,
                "color": color,
                "icon_url": icon_url,
                "category": step.get("category", "General"),
            }],
            "skill_metadata": [{
                "supporting_question": step.get("supporting_question", "Why is this step important?"),
                "media": step.get("media", []),
            }],
            "keywords": step_keywords,
        })

    skills_used = list({
        s.get("skill", "Unknown Skill")
        for s in llm_output.get("lesson_plan", [])
        if isinstance(s, dict) and s.get("skill")
    })

    lesson_pd_resources = PDResources(
        pd_resource_pdf_url=llm_output.get("pd_resource_pdf_url"),
        pd_resource_pdf_score=llm_output.get("pd_resource_pdf_score"),
        pd_resource_pdf_file_name=llm_output.get("pd_resource_pdf_file_name"),
        pd_resource_pdf_description=llm_output.get("pd_resource_pdf_description"),
        pd_resource_img_url=llm_output.get("pd_resource_img_url"),
        pd_resource_img_score=llm_output.get("pd_resource_img_score"),
        pd_resource_img_file_name=llm_output.get("pd_resource_img_file_name"),
        pd_resource_img_description=llm_output.get("pd_resource_img_description"),
    )

    badge_objectives = generate_badge_objectives(
        topic=request.get("topic"),
        subject=request.get("subject"),
        grade=request.get("grade")
    )

    response = {
        "topic": request.get("topic", "Unknown Topic"),
        "grade": request.get("grade", "Unknown Grade"),
        "subject": request.get("subject", "Unknown Subject"),
        "curriculum": request.get("curriculum", "Unknown Curriculum"),
        "blocks": blocks,
        "metadata": {
            "skills_used": skills_used,
            "cognitive_progression": llm_output.get("lesson_metadata", {}).get("cognitive_progression", []),
            "estimated_duration": f"{total_estimated_time} minutes",
            "difficulty_level": llm_output.get("lesson_metadata", {}).get("difficulty_assessment", "Unknown"),
            "scaffolding_summary": None,
            "time_breakdown": None,
            "adaptations_made": None,
        },
        "generated_at": datetime.utcnow().isoformat(),
        "scaffolds": [],
        "scaffold_resources": [],
        "steps": steps,
        "lesson_title": lesson_title,
        "lesson_no": lesson_no,
        "keywords": list(all_keywords),
        "pd_resources": lesson_pd_resources.dict(),
        "badge_objectives": badge_objectives,
    }

    if "program" in request:
        response["program"] = request["program"]
    if "learning_objective" in request:
        response["learning_objective"] = request["learning_objective"]

    logger.info(f"Transformed lesson with {len(all_keywords)} keywords and PD resources")
    return response

def main():
    # Generate initial lesson
    lesson_data = generate_initial_lesson()

    # Prepare enrichment data
    skill_color_list = [{"step": step["step"], "skill": step["skill"], "color": step["color"]} for step in lesson_data["steps"]]
    enrichment_data = enrich_steps(skill_color_list)

    # Enhance lesson with LLM
    enhanced_lesson = enhance_lesson_with_teacher_instructions(lesson_data, enrichment_data)

    # Transform into API response format (keywords preserved)
    request_meta = {
        "topic": lesson_data.get("topic"),
        "grade": lesson_data.get("grade"),
        "subject": lesson_data.get("subject"),
        "curriculum": lesson_data.get("curriculum"),
        "difficulty": lesson_data.get("difficulty"),
    }
    final_lesson = transform_llm_output_to_lesson_response(enhanced_lesson, request_meta)

    print(json.dumps(final_lesson, indent=2))


if __name__ == "__main__":
    main()