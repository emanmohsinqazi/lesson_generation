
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
    - supporting_questions (3-5 questions related to title and skill)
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
            "current_step_objective": step.get("step_objective", ""),   
            "suggested_time_minutes": int(
                initial.get("available_time_minutes", 60) / max(len(initial.get("steps", [])), 1)
            )
        })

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

SUPPORTING QUESTIONS EXCELLENCE CRITERIA:
Create 3-5 high-quality supporting questions that are:

1. **SKILL-ALIGNED**: Each question must specifically target the cognitive demands of the skill
2. **TOPIC-INTEGRATED**: Questions must be deeply connected to the lesson topic, not generic
3. **PROGRESSIVE DIFFICULTY**: Start with accessible questions and build to more complex thinking
4. **ACTIONABLE**: Questions should guide students toward specific learning actions
5. **ENGAGING**: Use language that sparks curiosity and invites exploration

SUPPORTING QUESTIONS EXAMPLES:

**Example 1: Skill = "Analyze", Topic = "Fractions"**
- "What patterns do you notice when comparing the numerators and denominators of these fractions?"
- "How does changing the denominator affect the size of each fraction piece?"
- "Which fractions are equivalent, and what evidence supports your conclusion?"
- "What happens to the fraction's value when you multiply both parts by the same number?"

**Example 2: Skill = "Extract", Topic = "Story Characters"**
- "What specific words does the author use to reveal the character's personality?"
- "Which character actions provide the strongest clues about their motivations?"
- "What dialogue passages tell us most about how characters relate to each other?"
- "How do the character's choices in key moments reveal their true values?"

**Example 3: Skill = "Synthesize", Topic = "Weather Systems"**
- "How do temperature, pressure, and humidity work together to create different weather patterns?"
- "What would happen if we combined the conditions from a high-pressure system with those from a storm front?"
- "How can we use multiple weather indicators to predict tomorrow's conditions?"
- "What connections exist between local weather observations and larger climate patterns?"

CRITICAL REQUIREMENT - SUPPORTING QUESTIONS FORMAT:
The "supporting_questions" field MUST be a JSON array of 3-5 string questions. DO NOT use a single string.

CORRECT FORMAT:
"supporting_questions": [
  "Question 1 text here?",
  "Question 2 text here?",
  "Question 3 text here?"
]

INCORRECT FORMAT (DO NOT USE):
"supporting_questions": "Single question text here?"

TASK:
For each step in the lesson:
- Keep the `block_type` exactly as given.
- Analyze the `skill` field and understand its cognitive requirements.
- Write a clear, student-friendly `title` that naturally integrates the topic with the skill's purpose.
- Rewrite the `description` to create authentic activities that require genuine practice of the specified skill within the topic context.
- Write the `step_definition` as one concise sentence that captures how the skill will be meaningfully applied.
- Write the `step_objective` as a clear learning objective that describes what learners should achieve in this step.
- Create exactly 3-5 exceptional `supporting_questions` AS AN ARRAY following the excellence criteria above. Each question must be skill-specific, topic-relevant, and designed to provoke deep thinking that advances both skill development and content understanding.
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
      "supporting_questions": ["Question 1?", "Question 2?", "Question 3?"],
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
        model="gpt-4o-mini",  # Changed from gpt-4.1-mini to gpt-4o-mini (correct model name)
        messages=[
            {"role": "system", "content": "You are a helpful curriculum lesson enhancer. You MUST return supporting_questions as an array of 3-5 strings, never as a single string."},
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
        
        # DEBUG: Log what we received from LLM
        logger.info(f"LLM Response parsed successfully. Steps count: {len(final_json.get('lesson_plan', []))}")
        for idx, step in enumerate(final_json.get('lesson_plan', [])):
            questions = step.get('supporting_questions', [])
            logger.info(f"Step {idx + 1} supporting_questions type: {type(questions)}, value: {questions}")
            
            # FIX: Ensure supporting_questions is always a list
            if isinstance(questions, str):
                logger.warning(f"Step {idx + 1}: LLM returned string instead of list. Converting...")
                final_json['lesson_plan'][idx]['supporting_questions'] = [questions]
            elif not isinstance(questions, list):
                logger.warning(f"Step {idx + 1}: Invalid type for supporting_questions. Setting default.")
                final_json['lesson_plan'][idx]['supporting_questions'] = ["Why is this step important?"]
            elif len(questions) == 0:
                logger.warning(f"Step {idx + 1}: Empty supporting_questions list. Setting default.")
                final_json['lesson_plan'][idx]['supporting_questions'] = ["Why is this step important?"]
                
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing failed: {e}")
        logger.error(f"Raw content: {final_content[:500]}")  # Log first 500 chars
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


# ================================================================
# STEP 2: Enhanced transform function with better debugging
# ================================================================

def _get_supporting_questions(step: dict) -> list:
    """
    Extract supporting questions from step data.
    Handles both new format (supporting_questions list) and old format (supporting_question string).
    Returns a list of 3-5 questions.
    """
    # Try new format first
    questions = step.get("supporting_questions", [])
    
    logger.info(f"_get_supporting_questions called. Type: {type(questions)}, Value: {questions}")
    
    # If we have a list and it's not empty, return it
    if isinstance(questions, list) and len(questions) > 0:
        return questions
    
    # Fall back to old format (single question)
    single_question = step.get("supporting_question")
    if single_question:
        if isinstance(single_question, str):
            logger.info(f"Using fallback single question: {single_question}")
            return [single_question]
        elif isinstance(single_question, list):
            return single_question
    
    # Default fallback
    logger.warning("No supporting questions found, using default")
    return ["Why is this step important?"]