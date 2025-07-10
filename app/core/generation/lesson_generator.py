import json
import uuid
import os
import logging
from typing import Optional, Dict, Any, List
from openai import OpenAI
from app.core.generation.generation_prompt import generation_prompt_fn
from app.core.rag.resource_retriever import ScaffoldResourceRetriever
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
json_path = os.path.join(project_root, 'data', 'skills', 'color_skills.json')


scaffold_resource_retriever = ScaffoldResourceRetriever()

async def generate_lesson_plan(
    topic: str,
    subject: str,
    grade: int,
    difficulty: float,
    step_count: int,
    available_time_minutes: int,
    curriculum: str = "General",
    preferred_blocks_input: Any = ""
) -> Optional[Dict[str, Any]]:
    color_skills = _load_color_skills()
    skills_by_color_str = "\n".join([f"- {color}: {', '.join(skills)}" for color, skills in color_skills.items()])

    # Normalize preferred_blocks_input to space-separated string
    if isinstance(preferred_blocks_input, list):
        preferred_blocks_input_str = " ".join(preferred_blocks_input)
    elif isinstance(preferred_blocks_input, str):
        preferred_blocks_input_str = preferred_blocks_input
    else:
        preferred_blocks_input_str = ""

    preferred_blocks = parse_block_preferences(preferred_blocks_input_str, step_count)
    preferred_block_pattern_str = ' → '.join(preferred_blocks)
    preferred_blocks_json = json.dumps(preferred_blocks)
    prompt=generation_prompt_fn(topic,subject,grade,curriculum,difficulty,available_time_minutes,step_count,preferred_blocks_input,preferred_block_pattern_str
                         ,skills_by_color_str,preferred_blocks_json)
    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert curriculum designer. Return only clean JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2500
        )

        content = response.choices[0].message.content
        content = _clean_json_content(content)
        parsed = json.loads(content)
        print(parsed,'parsed')
        parsed["generation_info"] = {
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

        # # Ensure each step has 3 teacher instructions
        # for step in parsed.get("lesson_plan", []):
        #     if len(step.get("teacher_instructions", [])) < 3:
        #         step["teacher_instructions"] = _generate_fallback_instructions(step)

        # # Retrieve scaffold matches
        # steps = parsed.get("lesson_plan", [])
        # if steps:
        #     for step in steps:
        #         step.setdefault("block", "")
        #         step.setdefault("skill", "")
        #     parsed["matching_scaffolds_by_step"] = await scaffold_resource_retriever.retrieve_resources_for_lesson_plan_steps(
        #         blocks=steps,
        #         top_k=2
        #     )

        return parsed

    except Exception as e:
        logger.error(f"Error in lesson generation: {e}")
        return None

def parse_block_preferences(preferred_blocks_input: str, step_count: int) -> List[str]:
    valid_blocks = ["sayit", "mapit", "buildit"]
    input_blocks = [b.strip().lower() for b in preferred_blocks_input.split() if b.strip().lower() in valid_blocks]

    if not input_blocks:
        pattern = (["sayit", "mapit", "buildit"] * ((step_count + 2) // 3))[:step_count]
    elif len(input_blocks) == 1:
        pattern = [input_blocks[0]] * step_count
    else:
        pattern = []
        for i in range(step_count):
            if i < len(input_blocks):
                pattern.append(input_blocks[i])
            else:
                pattern.append(input_blocks[-1])  # repeat last preferred block

    return [b.capitalize() for b in pattern]

def _generate_fallback_instructions(step: Dict[str, Any]) -> List[str]:
    skill = step.get("skill", "understand")
    return [
        f"Introduce the concept of {skill.lower()} with a relatable example.",
        f"Model how to {skill.lower()} through a guided activity.",
        f"Ask probing questions to check understanding of {skill.lower()}."
    ]

def _load_color_skills() -> Dict[str, List[str]]:
    with open(json_path, 'r') as file:
        color_skills_data = json.load(file)
    return color_skills_data



def _clean_json_content(content: str) -> str:
    return content.strip().removeprefix("```json").removesuffix("```").strip()

