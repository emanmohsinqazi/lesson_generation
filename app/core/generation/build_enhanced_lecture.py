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
    Also extracts 5 important keywords with definitions (returned as {word, definition}).
    Keywords are also attached to each step for proper saving.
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
            "suggested_time_minutes": int(
                initial.get("available_time_minutes", 60) / max(len(initial.get("steps", [])), 1)
            )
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

Also, based on the full lesson, extract exactly 5 important keywords with short, student-friendly definitions relevant to the topic.

RETURN JSON ONLY, NO MARKDOWN, NO EXPLANATION:

{{
  "lesson_plan": [
    {{"step": "...", "block_type": "...", "title": "...", "skill": "...", "color": "...",
      "category": "...", "complexity_level": "...", "complexity_level_description": "...",
      "description": "...", "step_definition": "...", "supporting_question": "...",
      "teacher_instructions": ["...", "...", "..."], "time_allocated_minutes": 15, "time_rationale": "..."}}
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
    for i, step in enumerate(final_json.get("lesson_plan", [])):
        step['keywords'] = [lesson_keywords[i % len(lesson_keywords)]] if lesson_keywords else []

    return {
        "lesson_plan": final_json.get("lesson_plan", []),
        "lesson_metadata": initial.get("lesson_metadata", {}),
        "matching_scaffolds_by_step": initial.get("matching_scaffolds_by_step", {}),
        "keywords": lesson_keywords
    }
