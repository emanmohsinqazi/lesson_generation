# import json
# from openai import OpenAI
# import logging
# from app.config import settings

# client = OpenAI(api_key=settings.openai_api_key)
# logger = logging.getLogger(__name__)


# def enhance_lesson_with_teacher_instructions(initial: dict, enrichment: list) -> dict:
#     """
#     Final LLM call to rewrite/enhance each step's:
#     - title
#     - description
#     - step_definition
#     - supporting_question
#     - teacher_instructions
#     - time_allocated + reason
#     Also extracts 9 important keywords with definitions (returned as {word, definition}).
#     Keywords are only stored at lesson level, NOT at step level.
#     """
#     steps_input = []
#     for step, enrich in zip(initial.get("steps", []), enrichment):
#         steps_input.append({
#             "step_id": step.get("id", "unknown"),
#             "block_type": step.get("block") or step.get("type"),
#             "skill": step.get("skill", "Unknown Skill"),
#             "color": step.get("color", "Green"),
#             "category": enrich.get("category", "General"),
#             "complexity_level": step.get("complexity_level", "Unknown"),
#             "complexity_level_description": step.get("complexity_level_description", ""),
#             "current_description": enrich.get("description", ""),
#             "current_step_definition": step.get("step_definition", []),
#             "suggested_time_minutes": int(
#                 initial.get("available_time_minutes", 60) / max(len(initial.get("steps", [])), 1)
#             )
#         })

#     # Extract unique skills and create dynamic skill context
#     unique_skills = list(set(step.get("skill", "Unknown Skill") for step in steps_input))
#     skills_context = ", ".join(unique_skills)

#     prompt = f"""
# You are an expert curriculum lesson designer with deep understanding of pedagogical skills and learning objectives.

# LESSON CONTEXT:
# - TOPIC: "{initial.get('topic', 'Unknown')}"
# - GRADE: "{initial.get('grade', 'Unknown')}"
# - SUBJECT: "{initial.get('subject', 'Unknown')}"
# - CURRICULUM: "{initial.get('curriculum', 'Unknown')}"
# - SKILLS TO DEVELOP: {skills_context}

# DYNAMIC SKILL-BASED DESIGN APPROACH:
# For each step, you must analyze the specific `skill` field and dynamically design the lesson content to authentically practice that skill within the context of the given topic. Consider what that skill fundamentally means in terms of cognitive processes and learning outcomes, then create activities that naturally develop that skill.

# Each skill represents a different type of thinking and learning. Design activities, questions, and instructions that genuinely require students to use that specific cognitive skill in meaningful ways related to the topic.

# TASK:
# For each step in the lesson:
# - Keep the `block_type` exactly as given.
# - Analyze the `skill` field and understand its cognitive requirements.
# - Write a clear, student-friendly `title` that naturally integrates the topic with the skill's purpose.
# - Rewrite the `description` to create authentic activities that require genuine practice of the specified skill within the topic context.
# - Write the step_definition as one concise sentence that captures how the skill will be meaningfully applied.
# - Create a `supporting_question` that naturally prompts the type of thinking associated with that skill.
# - Design exactly 3 practical `teacher_instructions` that help facilitate the skill development effectively.
# - Allocate the given `suggested_time_minutes` and provide a `time_rationale` that considers the cognitive demands of the skill and activity complexity.

# Extract exactly 9 important keywords with concise, student-appropriate definitions that support both the topic understanding and skill development throughout the lesson.

# RETURN JSON ONLY, NO MARKDOWN, NO EXPLANATION:

# {{
#   "lesson_plan": [
#     {{"step": "...", "block_type": "...", "title": "...", "skill": "...", "color": "...",
#       "category": "...", "complexity_level": "...", "complexity_level_description": "...",
#       "description": "...", "step_definition": "...", "supporting_question": "...",
#       "teacher_instructions": ["...", "...", "..."], "time_allocated_minutes": 15, "time_rationale": "..."}}
#   ],
#   "keywords": [
#     {{"word": "...", "definition": "..."}}
#   ]
# }}

# INPUT DATA:
# {json.dumps({"steps": steps_input}, indent=2)}
# """

#     response = client.chat.completions.create(
#         model="gpt-4.1-mini",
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
#     try:
#         final_json = json.loads(final_content)
#     except json.JSONDecodeError as e:
#         logger.error(f"JSON parsing failed: {e}")
#         return {
#             "lesson_plan": [],
#             "lesson_metadata": initial.get("lesson_metadata", {}),
#             "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {}),
#             "keywords": []
#         }

    
#     lesson_keywords = final_json.get("keywords", [])

#     return {
#         "lesson_plan": final_json.get("lesson_plan", []),
#         "lesson_metadata": initial.get("lesson_metadata", {}),
#         "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {}),
#         "keywords": lesson_keywords  
#     }
import json
from openai import OpenAI
import logging
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


def enhance_lesson_with_teacher_instructions(initial: dict, enrichment: list) -> dict:
    """
    Final LLM call to rewrite/enhance each step's:
    - title
    - description
    - step_definition
    - step_objective
    - supporting_question
    - teacher_instructions
    - time_allocated + reason
    Also extracts 9 important keywords with definitions (returned as {word, definition}).
    Keywords are only stored at lesson level, NOT at step level.
    """
    steps_input = []
    for step, enrich in zip(initial.get("steps", []), enrichment):
        steps_input.append({
            "step_id": step.get("id", "unknown"),
            "block_type": step.get("block") or step.get("type"),
            "skill": step.get("skill", "Unknown Skill"),
            "color": step.get("color", "Green"),
            "category": enrich.get("category", "General"),
            "complexity_level": step.get("complexity_level", "Unknown"),
            "complexity_level_description": step.get("complexity_level_description", ""),
            "current_description": enrich.get("description", ""),
            "current_step_definition": step.get("step_definition", []),
            "current_step_objective": step.get("step_objective", ""),   # <--- support existing if any
            "suggested_time_minutes": int(
                initial.get("available_time_minutes", 60) / max(len(initial.get("steps", [])), 1)
            )
        })

    # Extract unique skills and create dynamic skill context
    unique_skills = list(set(step.get("skill", "Unknown Skill") for step in steps_input))
    skills_context = ", ".join(unique_skills)

    prompt = f"""
You are an expert curriculum lesson designer with deep understanding of pedagogical skills and learning objectives.

LESSON CONTEXT:
- TOPIC: "{initial.get('topic', 'Unknown')}"
- GRADE: "{initial.get('grade', 'Unknown')}"
- SUBJECT: "{initial.get('subject', 'Unknown')}"
- CURRICULUM: "{initial.get('curriculum', 'Unknown')}"
- SKILLS TO DEVELOP: {skills_context}

DYNAMIC SKILL-BASED DESIGN APPROACH:
For each step, you must analyze the specific `skill` field and dynamically design the lesson content to authentically practice that skill within the context of the given topic. Consider what that skill fundamentally means in terms of cognitive processes and learning outcomes, then create activities that naturally develop that skill.

Each skill represents a different type of thinking and learning. Design activities, questions, and instructions that genuinely require students to use that specific cognitive skill in meaningful ways related to the topic.

TASK:
For each step in the lesson:
- Keep the `block_type` exactly as given.
- Analyze the `skill` field and understand its cognitive requirements.
- Write a clear, student-friendly `title` that naturally integrates the topic with the skill's purpose.
- Rewrite the `description` to create authentic activities that require genuine practice of the specified skill within the topic context.
- Write the `step_definition` as one concise sentence that captures how the skill will be meaningfully applied.
- Write the `step_objective` as a clear learning objective that describes what learners should achieve in this step.
- Create a `supporting_question` that naturally prompts the type of thinking associated with that skill.
- Design exactly 3 practical `teacher_instructions` that help facilitate the skill development effectively.
- Allocate the given `suggested_time_minutes` and provide a `time_rationale` that considers the cognitive demands of the skill and activity complexity.

Extract exactly 9 important keywords with concise, student-appropriate definitions that support both the topic understanding and skill development throughout the lesson.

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
      "step_objective": "...",
      "supporting_question": "...",
      "teacher_instructions": ["...", "...", "..."],
      "time_allocated_minutes": 15,
      "time_rationale": "..."
    }}
  ],
  "keywords": [
    {{"word": "...", "definition": "..."}}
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

    try:
        final_json = json.loads(final_content)
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing failed: {e}")
        return {
            "lesson_plan": [],
            "lesson_metadata": initial.get("lesson_metadata", {}),
            "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {}),
            "keywords": []
        }

    lesson_keywords = final_json.get("keywords", [])

    return {
        "lesson_plan": final_json.get("lesson_plan", []),
        "lesson_metadata": initial.get("lesson_metadata", {}),
        "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {}),
        "keywords": lesson_keywords
    }
