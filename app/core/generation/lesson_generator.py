import json
import uuid
import logging
from typing import Optional, Dict, Any, List
from openai import OpenAI
from app.core.generation.first_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.config import settings
from app.core.generation.get_resources_url import get_relevant_videos
client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


def generate_unique_lesson_title(
    topic: str,
    subject: str,
    grade: int,
    steps: List[Dict[str, Any]]
) -> str:
    """
    Ask OpenAI to produce a concise, relevant, unique-ish lesson title.
    """
    try:
        prompt = f"""
Generate a creative, concise, relevant, and classroom-appropriate lesson title
for a lesson in the subject of {subject} on the topic "{topic}" for grade {grade}.

Here are the finalized steps (titles/skills/briefs):
{json.dumps([{k: v for k, v in s.items() if k in ("title", "skill", "description", "step_definition")} for s in steps], indent=2)}

Rules:
- Keep it under 12 words.
- Avoid quotes, punctuation-heavy forms, and emojis.
- Make it specific to this plan (not generic like "Lesson on {topic}").

Return ONLY the title text, nothing else.
""".strip()

        resp = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant who creates concise, specific, and professional lesson titles."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=32,
        )
        title = (resp.choices[0].message.content or "").strip()
        
        return title if title else f"Lesson on {topic}"
    except Exception as e:
        logger.error(f"Error generating lesson title: {e}")
        return f"Lesson on {topic}"


def _normalize_initial_to_steps(initial: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Make sure we always have a list of steps with (step, color, skill, block/type).
    """
    if isinstance(initial, str):
        try:
            initial = json.loads(initial)
        except Exception:
            raise ValueError("Initial LLM output was a string but not valid JSON.")

    if isinstance(initial.get("steps"), list) and initial["steps"]:
        normalized = []
        for i, s in enumerate(initial["steps"]):
            normalized.append({
                "step": s.get("step", i + 1),
                "color": s.get("color"),
                "skill": s.get("skill"),
                "block": s.get("block") or s.get("type") or "SayIt",
                **s,
            })
        initial["steps"] = normalized
        return normalized

    lp = initial.get("lesson_plan")
    if isinstance(lp, list) and lp:
        normalized = []
        for i, s in enumerate(lp):
            normalized.append({
                "step": s.get("step", i + 1),
                "color": s.get("color"),
                "skill": s.get("skill"),
                "block": s.get("block_type") or s.get("block") or "SayIt",
                **s,
            })
        initial["steps"] = normalized
        return normalized

    raise ValueError("Initial LLM output did not include 'steps' or 'lesson_plan'.")


def _normalize_enhanced_to_lesson_plan(enhanced: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Guarantee we end with enhanced['lesson_plan'] and convert step_definition to a string.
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

async def generate_lesson_plan(
    topic: str,
    subject: str,
    grade: int,
    difficulty: float,
    step_count: int,
    available_time_minutes: int,
    program: str,
    curriculum: str = "General",
    preferred_blocks: Optional[List[str]] = None,
    learning_objective: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Integrated lesson generation:
      1) Base lesson
      2) Enrich skills
      3) Enhance with descriptions/instructions
      4) Normalize step_definition
      5) Generate unique lesson_title
      6) Attach relevant YouTube links
    """
    try:
        if preferred_blocks is None:
            preferred_blocks = ["SayIt", "MapIt"]

        # 1. Initial lesson
        initial = generate_initial_lesson(
            topic=topic,
            subject=subject,
            grade=grade,
            difficulty=difficulty,
            step_count=step_count,
            available_time_minutes=available_time_minutes,
            curriculum=curriculum,
            preferred_blocks=preferred_blocks,
            program=program,
            learning_objective=learning_objective
        )

        # Normalize & enrich
        initial_steps = _normalize_initial_to_steps(initial)
        skill_color_list = [
            {"step": s.get("step"), "skill": s.get("skill"), "color": s.get("color")}
            for s in initial_steps
        ]
        enrichment = enrich_steps(skill_color_list)
        enhanced = enhance_lesson_with_teacher_instructions(initial, enrichment)
        final_steps = _normalize_enhanced_to_lesson_plan(enhanced)

        # Generate lesson title
        enhanced["lesson_title"] = generate_unique_lesson_title(topic, subject, grade, final_steps)

        if "keywords" not in enhanced or not isinstance(enhanced["keywords"], list):
            enhanced["keywords"] = []

        # --- Collect YouTube links for each step ---
        youtube_links: List[str] = []
        for step in final_steps:
            step_title = step.get("title", "")
            step_desc = step.get("description", "")
            step_skill = step.get("skill", "")

            matches = get_relevant_videos(topic, step_skill, step_title, step_desc, top_k=1)

            # Always extend with valid URLs
            youtube_links.extend([m["url"] for m in matches if m.get("url")])

        enhanced["youtube_links"] = youtube_links

        # Generation metadata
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
                "preferred_blocks": preferred_blocks,
                "program": program,
                "learning_objective": learning_objective,
            },
            "lesson_count": 1,
            "step_count": len(initial_steps),
        }

        # Defaults
        enhanced.setdefault("topic", topic)
        enhanced.setdefault("subject", subject)
        enhanced.setdefault("grade", grade)
        enhanced.setdefault("curriculum", curriculum)

        return enhanced

    except Exception as e:
        logger.error(f"Error in lesson generation: {e}")
        return None
