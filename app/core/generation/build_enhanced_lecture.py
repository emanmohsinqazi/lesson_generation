# import os
# import json
# import uuid
# from openai import OpenAI
# from dotenv import load_dotenv

# from First_call import generate_initial_lesson
# from enrich_steps import enrich_steps

# load_dotenv()
# api_key = os.getenv("OPENAI_API_KEY")
# client = OpenAI(api_key=api_key)


# def generate_final_enhanced_lesson():
    
#     lesson_data = generate_initial_lesson()

#     # building list of color + skill pairs
#     skill_color_list = []
#     for step in lesson_data["steps"]:
#         skill_color_list.append({
#             "step": step["step"],
#             "skill": step["skill"],
#             "color": step["color"]
#         })

    
#     enrichment_data = enrich_steps(skill_color_list)

#     #  final enhancement prompt
#     lesson_id = lesson_data["lesson_id"]
#     topic = "Photosynthesis"
#     grade = "5"
#     subject = "Science"
#     curriculum = "UK KS2"
#     difficulty = 0.9

#     combined_input = {
#         "lesson_steps": lesson_data["steps"],
#         "enrichment_data": enrichment_data
#     }

#     final_prompt = f"""
# You are an expert lesson designer.

# TASK:
# You must combine two data parts:
# 1️ `lesson_steps` — raw steps with block, color, skill, complexity.
# 2️ `enrichment_data` — details for each skill+color, including:
#    - `description`
#    - `step_definition`
#    - `icon_url`
#    - `example_question`
#    - `category` (Biology)
#    - `framework_guidance` (teacher help)
#    - `cognitive_complexity_levels` (more teacher help)

# GOAL:
# For each step:
# - Keep `block` (type), `color`, `skill`, and `complexity_level` as given.
# - Use `enrichment_data.description` as `description`. Make it clear and student-friendly.
# - Use `enrichment_data.step_definition` as the **only item** in `step_defination` (must be an array with 1 string).
# - Add the `icon_url` and `category` under `skill`.
# - Add `supporting_question` from `enrichment_data.example_question`.
# - Add `complexity_level_description` from `cognitive_complexity_levels.getting_started.description`.
# - Create **3 teacher_instructions**:
#    1. Use `framework_guidance.key_principle`
#    2. Use `cognitive_complexity_levels.getting_started.example`
#    3. Use `cognitive_complexity_levels.getting_started.question_stem`
# - The `title` must summarize the step clearly (student-friendly).
# - Keep text short and easy to read.

# FORMAT:
# Return JSON ONLY:
# {{
#   "topic": "{topic}",
#   "grade": "{grade}",
#   "subject": "{subject}",
#   "curriculum": "{curriculum}",
#   "difficulty": {difficulty},
#   "blocks": [
#     {{
#       "id": "step_1",
#       "type": "...",
#       "title": "...",
#       "description": "...",
#       "step_defination": ["..."],  // exactly 1 string from enrichment
#       "skill": {{
#         "name": "...",
#         "color": "...",
#         "icon_url": "...",
#         "category": "..."
#       }},
#       "supporting_question": "...",
#       "complexity_level": "...",
#       "complexity_level_description": "...",
#       "teacher_instructions": [
#         "...",
#         "...",
#         "..."
#       ]
#     }},
#     ...
#   ]
# }}

# IMPORTANT:
# - Title must say what students will do.
# - Description explains why.
# - Do not remove `step_defination`. It must come from `enrichment_data.step_definition` only.
# - Return valid JSON only. No markdown, no explanation.

# INPUT:
# {json.dumps(combined_input, indent=2)}
# """

#     response = client.chat.completions.create(
#         model="gpt-4o",
#         messages=[
#             {"role": "system", "content": "You are a helpful curriculum lesson enhancer."},
#             {"role": "user", "content": final_prompt}
#         ]
#     )

#     final_content = response.choices[0].message.content.strip()

#     if final_content.startswith("```json"):
#         final_content = final_content.lstrip("```json").rstrip("```").strip()
#     elif final_content.startswith("```"):
#         final_content = final_content.lstrip("```").rstrip("```").strip()

#     final_lesson = json.loads(final_content)

#     return final_lesson


# if __name__ == "__main__":
#     final_result = generate_final_enhanced_lesson()
#     print(json.dumps(final_result, indent=2))
# build_enhanced_lecture.py
# import os
# import json
# from openai import OpenAI
# from dotenv import load_dotenv

# from app.core.generation.First_call import generate_initial_lesson
# from app.core.generation.enrich_steps import enrich_steps
# import logging
# from app.config import settings
# import openai


# # Set the global API key

# client = OpenAI(api_key=settings.openai_api_key)
# logger = logging.getLogger(__name__)


# def enhance_lesson_with_teacher_instructions(initial: dict, enrichment: list) -> dict:
#     """
#     Final LLM call to rewrite/enhance each step’s:
#     - title
#     - description
#     - step_definition
#     - supporting_question
#     - teacher_instructions
#     - time_allocated + reason
#     """
#     steps_input = []
#     for step, enrich in zip(initial.get("steps", []), enrichment):
#         steps_input.append({
#             "step_id": step.get("id", "unknown"),
#             "block_type": step.get("block") or step.get("type"),  # Use block/type from First_call
#             "skill": step.get("skill", "Unknown Skill"),
#             "color": step.get("color", "Green"),
#             "category": enrich.get("category", "General"),
#             "complexity_level": step.get("complexity_level", "Unknown"),
#             "complexity_level_description": step.get("complexity_level_description", ""),
#             "current_description": enrich.get("description", ""),
#             "current_step_definition": step.get("step_definition", []),
#             "suggested_time_minutes": int(initial.get("available_time_minutes", 60) / len(initial.get("steps", [])))
#         })

#     prompt = f"""
# You are an expert curriculum lesson designer.

# TOPIC: "{initial.get('topic', 'Unknown')}"
# GRADE: "{initial.get('grade', 'Unknown')}"
# SUBJECT: "{initial.get('subject', 'Unknown')}"
# CURRICULUM: "{initial.get('curriculum', 'Unknown')}"

# TASK:
# For each step in the lesson:
# - Keep the `block_type` exactly as given.
# - Write a clear, student-friendly `title` that summarizes the action or task.
# - Rewrite the `description` so it directly connects to the topic and step goal.
# - Rewrite the `step_definition` in clear steps.
# - Add a clear `supporting_question` for students to think deeper.
# - Add exactly 3 short `teacher_instructions` to guide the teacher.
# - Allocate the given `suggested_time_minutes` for the step and explain WHY this much time is needed in a `time_rationale`.


# RETURN JSON ONLY, NO MARKDOWN, NO EXPLANATION:

# {{
#   "lesson_plan": [
#     {{
#       "step": "...",
#       "block_type": "...",
#       "title": "...",
#       "skill": "...",
#       "color": "...",
#       "category": "...",
#       "complexity_level": "...",
#       "complexity_level_description": "...",
#       "description": "...",
#       "step_definition": ["..."],
#       "supporting_question": "...",
#       "teacher_instructions": ["...", "...", "..."],
#       "time_allocated_minutes": 15,
#       "time_rationale": "..."
#     }}
#   ]
# }}

# INPUT DATA:
# {json.dumps({"steps": steps_input}, indent=2)}
# """

#     response = client.chat.completions.create(
#         model="gpt-4.1",
#         messages=[
#             {"role": "system", "content": "You are a helpful curriculum lesson enhancer."},
#             {"role": "user", "content": prompt}
#         ]
#     )

#     final_content = response.choices[0].message.content.strip()
#     if final_content.startswith("```json"):
#         final_content = final_content[7:].strip().rstrip("```").strip()
#     elif final_content.startswith("```"):
#         final_content = final_content[3:].strip().rstrip("```").strip()

#     final_json = json.loads(final_content)

#     return {
#         "lesson_plan": final_json.get("lesson_plan", []),
#         "lesson_metadata": initial.get("lesson_metadata", {}),
#         "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {})
#     }
import json
from openai import OpenAI
import logging
from app.config import settings
client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


def enhance_lesson_with_teacher_instructions(initial: dict, enrichment: list) -> dict:
    """
    Final LLM call to rewrite/enhance each step’s:
    - title
    - description
    - step_definition
    - supporting_question
    - teacher_instructions
    - time_allocated + reason
    """
    steps_input = []
    for step, enrich in zip(initial.get("steps", []), enrichment):
        steps_input.append({
            "step_id": step.get("id", "unknown"),
            "block_type": step.get("block") or step.get("type"),  # Use block/type from First_call
            "skill": step.get("skill", "Unknown Skill"),
            "color": step.get("color", "Green"),
            "category": enrich.get("category", "General"),
            "complexity_level": step.get("complexity_level", "Unknown"),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "current_description": enrich.get("description", ""),
            "current_step_definition": step.get("step_definition", []),
            "suggested_time_minutes": int(initial.get("available_time_minutes", 60) / len(initial.get("steps", [])))
        })

    prompt = f"""
You are an expert curriculum lesson designer.

TOPIC: "{initial.get('topic', 'Unknown')}"
GRADE: "{initial.get('grade', 'Unknown')}"
SUBJECT: "{initial.get('subject', 'Unknown')}"
CURRICULUM: "{initial.get('curriculum', 'Unknown')}"

TASK:
For each step in the lesson:
- Keep the `block_type` exactly as given.
- Write a clear, student-friendly `title` that summarizes the action or task.
- Rewrite the `description` so it directly connects to the topic and step goal.
- Write the step_definition as one concise descriptive sentence, not a list.
- Add a clear `supporting_question` for students to think deeper.
- Add exactly 3 short `teacher_instructions` to guide the teacher.
- Allocate the given `suggested_time_minutes` for the step and explain WHY this much time is needed in a `time_rationale`.

RETURN JSON ONLY, NO MARKDOWN, NO EXPLANATION:

{{
  "lesson_plan": [
    {{
      "step": "...",
      "block_type": "...",
      "title": "...",
      "skill": "...",
      "color": "...",
      "category": "...",
      "complexity_level": "...",
      "complexity_level_description": "...",
      "description": "...",
      "step_definition": "...",
      "supporting_question": "...",
      "teacher_instructions": ["...", "...", "..."],
      "time_allocated_minutes": 15,
      "time_rationale": "..."
    }}
  ]
}}

INPUT DATA:
{json.dumps({"steps": steps_input}, indent=2)}
"""

    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": "You are a helpful curriculum lesson enhancer."},
            {"role": "user", "content": prompt}
        ]
    )

    final_content = response.choices[0].message.content.strip()
    if final_content.startswith("```json"):
        final_content = final_content[7:].strip().rstrip("```").strip()
    elif final_content.startswith("```"):
        final_content = final_content[3:].strip().rstrip("```").strip()

    final_json = json.loads(final_content)

    return {
        "lesson_plan": final_json.get("lesson_plan", []),
        "lesson_metadata": initial.get("lesson_metadata", {}),
        "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {})
    }