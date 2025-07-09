import asyncio
import json
from typing import Dict, Any, List
from app.utils.logging import get_logger
from app.core.generation.prompt_builder import prompt_builder
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.resource_fetcher import fetch_relevant_resources_for_skills

from openai import OpenAI

logger = get_logger(__name__)
client = OpenAI()

# Example Input for GPT Prompt
EXAMPLE_INPUT = {
  "grade": "Grade 5",
  "curriculum": "UK KS2",
  "subject": "Computer",
  "topic": "Flowchart",
  "difficulty": 0.5,
  "step_count": 3,
  "preferred_blocks": ["MapIt", "SayIt"],
  "available_time_minutes": 45,
  "prefer_variety": True,
  "time_flexibility": "moderate"
}

# Corresponding example output lesson format
EXAMPLE_OUTPUT_FORMAT_DESCRIPTION = """
# The output should follow this example format:
{
  "lesson_id": "lesson_Flowchart",
  "topic": "Flowchart",
  "grade": "Grade 5",
  "subject": "Computer",
  "curriculum": "UK KS2",
  "difficulty": 0.5,
  "blocks": [
    {
      "id": "step_1",
      "type": "MapIt",
      "title": "Students will identify the basic symbols and structure of a flowchart.",
      "description": "Foundation building through visual identification.",
      "steps": ["..."],
      "teacher_instructions": ["..."],
      "resources": [
        {"type": "pdf", "name": "Mind Map.pdf", ...},
        {"type": "pdf", "name": "Venn Diagram.pdf", ...}
      ]
    },
    ...
  ],
  "metadata": {
    "skills_used": ["Explain", "Identify", "Sequence"],
    "cognitive_progression": ["Green", "Blue", "Yellow"],
    "estimated_duration": "45 minutes"
  }
}
"""

async def generate_enhanced_lesson_with_resources(input_params: Dict[str, Any]) -> Dict[str, Any]:
    # Step 1: Generate lesson skeleton from OpenAI
    logger.info("Generating base lesson plan...")
    lesson_plan = await generate_lesson_plan(input_params)

    # Step 2: Fetch RAG resources for each step
    logger.info("Fetching RAG resources for each step...")
    rag_context = await fetch_relevant_resources_for_skills(
        topic=input_params["topic"],
        curriculum=input_params["curriculum"],
        skill_blocks=lesson_plan["blocks"]
    )

    # Step 3: Enhance each step using OpenAI and prompt_builder
    logger.info("Enhancing each block using PromptBuilder and OpenAI...")
    enhanced_blocks = []
    for i, step in enumerate(lesson_plan["blocks"], start=1):
        skill = step["skill"]
        block_type = step["type"]
        rag_text = rag_context.get(str(i), "")

        context = {
            "subject": input_params["subject"],
            "topic": input_params["topic"],
            "grade": input_params["grade"],
            "curriculum": input_params["curriculum"],
            "difficulty": input_params["difficulty"],
            "curriculum_context": rag_text
        }

        prompt = prompt_builder.build_block_prompt(
            skill=skill,
            context=context,
            rag_context=rag_text
        )

        # OpenAI call
        logger.info(f"Generating enhanced block for step {i}...")
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert lesson designer. Use the example input/output for structure."},
                {"role": "user", "content": prompt + "\n\nEXAMPLE INPUT:\n" + json.dumps(EXAMPLE_INPUT, indent=2) + "\n\nEXAMPLE OUTPUT FORMAT:\n" + EXAMPLE_OUTPUT_FORMAT_DESCRIPTION}
            ],
            temperature=0.6,
            max_tokens=1500
        )

        output = response.choices[0].message.content
        parsed_block = prompt_builder.validate_prompt_output(output)
        parsed_block["id"] = f"step_{i}"
        parsed_block["type"] = block_type
        parsed_block["skill"] = skill

        enhanced_blocks.append(parsed_block)

    # Step 4: Final output
    full_lesson = {
        "lesson_id": f"lesson_{input_params['topic']}",
        "topic": input_params["topic"],
        "grade": input_params["grade"],
        "subject": input_params["subject"],
        "curriculum": input_params["curriculum"],
        "difficulty": input_params["difficulty"],
        "blocks": enhanced_blocks,
        "metadata": {
            "skills_used": [block["skill"]["name"] for block in enhanced_blocks],
            "cognitive_progression": [block["skill"]["color"] for block in enhanced_blocks],
            "estimated_duration": f"{input_params['available_time_minutes']} minutes"
        },
        "scaffold_resources": rag_context
    }

    return full_lesson


if __name__ == "__main__":
    async def test():
        lesson_input = EXAMPLE_INPUT
        result = await generate_enhanced_lesson_with_resources(lesson_input)
        print(json.dumps(result, indent=2))

    asyncio.run(test())
 