import os
import json
import uuid
import asyncio
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
from app.core.rag.resource_retriever import ScaffoldResourceRetriever
from app.core.rag.s3_utils import get_skill_card_signed_url 
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key)
logger = logging.getLogger(__name__)
scaffold_resource_retriever = ScaffoldResourceRetriever()

async def generate_lesson_plan(
    topic: str,
    subject: str,
    grade: int,
    difficulty: float,
    step_count: int,
    available_time_minutes: int,
    curriculum: str = "General",
    preferred_blocks_input: Any = "",
    prefer_variety: Optional[bool] = False,
    time_flexibility: Optional[str] = "moderate"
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
    prompt = f"""
You are an expert curriculum designer using the Structural Learning Framework.

LESSON REQUIREMENTS:
- Topic: {topic}
- Subject: {subject}
- Grade: {grade}
- Curriculum: {curriculum}
- Difficulty Level: {difficulty} (0.0 = very easy, 1.0 = very challenging)
- Total Available Time: {available_time_minutes} minutes
- Required Steps: {step_count}
- Teacher's Preferred Blocks: {preferred_blocks_input or "None (Use SayIt → MapIt → BuildIt in increasing order)"}

BLOCK ASSIGNMENT LOGIC:
- Use blocks for each step in this sequence: {preferred_block_pattern_str}
- If preferred blocks are ["SayIt"], use SayIt for all steps.
- If preferred blocks are ["SayIt", "MapIt"], use SayIt for step 1, MapIt for step 2 and onwards.
- If preferred blocks are ["SayIt", "BuildIt"], use SayIt for step 1, BuildIt for the rest.
- If no preference is given, default to SayIt → MapIt → BuildIt pattern.

BLOCK DESCRIPTIONS:
- SayIt: Verbal explanation and discussion
- MapIt: Visual thinking and comparison
- BuildIt: Hands-on creation and problem solving

Your task: Follow the same logic based on the provided preference list.  
The first block goes to Step 1, second to Step 2, and repeat the last preferred block for remaining steps if needed.

COLOR & SKILLS:
{skills_by_color_str}

COLOR TO LEVELS:
- Green: Getting Started
- Blue: Organizing Ideas
- Yellow: Critical Thinking
- Orange: Communicating Understanding
- Red: Applying Knowledge

COMPLEXITY LEVELS:
- Getting Started → "Simple, straightforward tasks with basic engagement."
- Thinking Harder → "Requires more detail, connections, or deeper thinking."
- Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."

INSTRUCTIONS FOR EACH STEP:
Generate exactly {step_count} instructional steps for a learning activity. Each step must:
- Use the next preferred block in order
- Assign a color from the skill tiers in this order: Green → Blue → Yellow → Orange → Red
- Pick one matching skill from the assigned color tier
- Add `color_level` (from color)
- Based on your judgment of each step, assign:
  - `complexity_level`: One of ["Getting Started", "Thinking Harder", "Stretching Thinking"]
  - `complexity_level_description`: Pick the matching description from below:

    - Getting Started → "Simple, straightforward tasks with basic engagement."
    - Thinking Harder → "Requires more detail, connections, or deeper thinking."
    - Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."
- Provide:
  - step_number
  - block
  - color, color_level
  - skill, learning_objective
  - complexity_level and its description
  - estimated_minutes
  - activity_focus
  - teacher_instructions (3 concise bullet points)

FORMAT:
Return clean JSON like this:
{{
  "lesson_plan": [
    {{
      "step_number": 1,
      "block": "SayIt",
      ...
    }}
  ],
  "lesson_metadata": {{
    "total_estimated_time": 35,
    "cognitive_progression": ["Green", "Blue"],
    "block_variety": {preferred_blocks_json},
    ...
  }}
}}

EXAMPLE INPUT:
{{
  "grade": "Grade 4",
  "curriculum": "UK KS2",
  "subject": "Computer",
  "topic": "Flowchart Basics",
  "difficulty": 0.5,
  "step_count": 3,
  "preferred_blocks": ["SayIt", "MapIt"],
  "available_time_minutes": 45,
  "prefer_variety": true,
  "time_flexibility": "moderate"
}}

EXPECTED OUTPUT:
{{
  "lesson_plan": [
    {{
      "step_number": 1,
      "block": "SayIt",
      "color": "Green",
      "color_level": "Getting Started",
      "skill": "Identify",
      "learning_objective": "Students will identify the common symbols used in flowcharts.",
      "complexity_level": "Getting Started",
      "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
      "estimated_minutes": 12,
      "activity_focus": "Introduce students to basic flowchart symbols.",
      "teacher_instructions": [
        "Display key symbols on a slide.",
        "Ask students what they think each symbol means.",
        "Explain the purpose of each symbol."
      ]
    }},
    {{
      "step_number": 2,
      "block": "MapIt",
      "color": "Blue",
      "color_level": "Organizing Ideas",
      "skill": "Sequence",
      "learning_objective": "Students will organize a simple process into a flowchart structure.",
      "complexity_level": "Thinking Harder",
      "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
      "estimated_minutes": 15,
      "activity_focus": "Students map out steps of a familiar activity using flowchart shapes.",
      "teacher_instructions": [
        "Provide cutouts of symbols.",
        "Ask students to arrange them in the correct order.",
        "Discuss the flow of information."
      ]
    }},
    {{
      "step_number": 3,
      "block": "MapIt",
      "color": "Yellow",
      "color_level": "Critical Thinking",
      "skill": "Evaluate",
      "learning_objective": "Students will evaluate a flowchart and suggest improvements.",
      "complexity_level": "Stretching Thinking",
      "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
      "estimated_minutes": 18,
      "activity_focus": "Students critique an existing flowchart for clarity and logic.",
      "teacher_instructions": [
        "Show two flowcharts for the same process.",
        "Ask students which one communicates better and why.",
        "Lead discussion on clarity and improvements."
      ]
    }}
  ],
  "lesson_metadata": {{
    "total_estimated_time": 45,
    "cognitive_progression": ["Green", "Blue", "Yellow"],
    "block_variety": {preferred_blocks_json},
    "difficulty_assessment": "Appropriate for grade level with moderate challenge"
  }}
}}

"""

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

        # Ensure each step has 3 teacher instructions
        for step in parsed.get("lesson_plan", []):
            if len(step.get("teacher_instructions", [])) < 3:
                step["teacher_instructions"] = _generate_fallback_instructions(step)

        # Retrieve scaffold matches
        steps = parsed.get("lesson_plan", [])
        if steps:
            for step in steps:
                step.setdefault("block", "")
                step.setdefault("skill", "")
            parsed["matching_scaffolds_by_step"] = await scaffold_resource_retriever.retrieve_resources_for_lesson_plan_steps(
                blocks=steps,
                top_k=2
            )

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
    return {
        "Green": ["eliminate", "extract", "identify", "retrieve"],
        "Blue": ["categorise", "compare", "connect", "rank", "sequence"],
        "Yellow": ["amplify", "exemplify", "explain", "validate", "verify"],
        "Orange": ["adjective", "adverbs", "conjunction", "prepositions", "target vocabulary", "verbs"],
        "Red": [
            "combine", "complete", "designate", "elaborate",
            "generalise", "generate questions", "hypothesis",
            "imagine", "infer", "integrate", "judge", "new perspective", "summarize"
        ]
    }



def _clean_json_content(content: str) -> str:
    return content.strip().removeprefix("```json").removesuffix("```").strip()

# def parse_block_preferences(preferred_blocks_input: str, step_count: int) -> List[str]:
#     valid_blocks = ["sayit", "mapit", "buildit"]
#     input_blocks = [b.strip().lower() for b in preferred_blocks_input.split() if b.strip().lower() in valid_blocks]

#     if not input_blocks:
#         # Default increasing progression
#         pattern = ["SayIt", "MapIt", "BuildIt"]
#         return (pattern * ((step_count + 2) // 3))[:step_count]

#     input_blocks = sorted(set(input_blocks), key=lambda b: valid_blocks.index(b))

#     if len(input_blocks) == 1:
#         return [input_blocks[0].capitalize()] * step_count

#     # Use increasing sequence logic:
#     # Step 1: use the earliest (e.g., SayIt)
#     # Step 2 and beyond: use next in list (or last repeated)
#     result = []
#     result.append(input_blocks[0].capitalize())

#     if len(input_blocks) == 2:
#         result += [input_blocks[1].capitalize()] * (step_count - 1)
#     else:
#         pattern = [b.capitalize() for b in input_blocks]
#         result += (pattern * ((step_count - 1 + len(pattern) - 1) // len(pattern)))[:step_count - 1]

#     return result

from datetime import datetime
import logging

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
                skill = scaffold.get("skill", "")
                color = scaffold.get("color", "Green")
                icon_url = get_skill_card_signed_url(color, skill)

                resources.append({
                    "type": scaffold.get("content_type", "Document"),
                    "name": scaffold.get("file_name", "Untitled Resource"),
                    "url": scaffold.get("file_path", ""),
                    "file_name": scaffold.get("file_name"),
                    "file_path": scaffold.get("file_path"),
                    "scaffold_type": scaffold.get("scaffold_type"),
                    "skill_name": skill,
                    "content": scaffold.get("content", ""),
                    "icon_url": icon_url
                })
            except Exception as e:
                logger.warning(f"Error extracting scaffold resource for step {i}: {e}")

        
        skill_name = step.get("skill", "Unknown Skill")
        color = step.get("color", "Green")
        skill_icon_url = get_skill_card_signed_url(color, skill_name)

        blocks.append({
            "id": f"step_{i}",
            "type": step.get("block", "SayIt"),
            "title": step.get("learning_objective", f"Step {i}"),
            "description": step.get("activity_focus", ""),
            "steps": [step.get("learning_objective", "")],
            "skill": {
                "name": skill_name,
                "color": color,
                "icon_url": skill_icon_url,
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
        "lesson_id": f"lesson_{request.get('topic', 'unknown_topic').replace(' ', '_')}",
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