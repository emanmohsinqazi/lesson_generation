import os
import json
import uuid
from openai import OpenAI
from dotenv import load_dotenv
import logging
from app.config import settings

load_dotenv()


client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


def load_lesson_examples():
    """Load lesson examples from JSON file"""
    try:
        examples_path = os.path.join(os.path.dirname(__file__), "lesson_examples.json")
        with open(examples_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error("lesson_examples.json not found")
        return {"examples": []}
    except json.JSONDecodeError:
        logger.error("Invalid JSON in lesson_examples.json")
        return {"examples": []}


def generate_initial_lesson(
    topic: str,
    subject: str,
    curriculum: str,
    grade: str,
    difficulty: float,
    available_time_minutes: int,
     step_count: int,
    preferred_blocks: list,
    program: str,
    learning_objective: str = None  
) -> dict:
    if step_count > 6:
        raise ValueError("Step count cannot exceed 6. Please provide step_count ≤ 6.")
    allowed_colors = ["Green", "Blue", "Yellow", "Orange", "Red"]
    color_order = {"Green": 1, "Blue": 2, "Yellow": 3, "Orange": 4, "Red": 5}
    lesson_id = str(uuid.uuid4())

   
    if difficulty >= 0.9 and available_time_minutes >= 100:
        spread_colors = ["Red"] * step_count
    elif difficulty >= 0.9 and available_time_minutes < 40:
        spread_colors = (["Green", "Blue"] * ((step_count // 2) + 1))[:step_count]
    elif difficulty >= 0.9 and available_time_minutes >= 60:
        spread_colors = (["Yellow", "Orange", "Red"] * ((step_count // 3) + 1))[:step_count]
    elif 0.7 <= difficulty < 0.9 and available_time_minutes >= 80:
        spread_colors = (["Yellow", "Orange"] * ((step_count // 2) + 1))[:step_count]
    elif 0.7 <= difficulty < 0.9 and available_time_minutes < 60:
        spread_colors = (["Green", "Blue"] * ((step_count // 2) + 1))[:step_count]
    elif 0.4 <= difficulty < 0.7 and available_time_minutes >= 60:
        spread_colors = (["Green", "Blue", "Yellow"] * ((step_count // 3) + 1))[:step_count]
    elif 0.4 <= difficulty < 0.7 and available_time_minutes < 60:
        spread_colors = (["Green", "Blue"] * ((step_count // 2) + 1))[:step_count]
    elif difficulty < 0.4 and available_time_minutes >= 60:
        spread_colors = (["Green", "Blue", "Yellow"] * ((step_count // 3) + 1))[:step_count]
    else:
        
        repeat = step_count // len(allowed_colors)
        remainder = step_count % len(allowed_colors)
        spread_colors = (allowed_colors * repeat) + allowed_colors[:remainder]

    
    spread_colors = sorted(spread_colors[:step_count], key=lambda c: color_order[c])
    
    # Load examples from JSON file
    EXAMPLES = load_lesson_examples()
    
    objective_text = f"- Learning Objective: {learning_objective}" if learning_objective else ""

    prompt = f"""
# You are an expert curriculum designer.

# LESSON SPECIFICATIONS:
Topic: {topic}
- Subject: {subject}
- Curriculum: {curriculum}
- Program: {program}
- Grade: {grade}
- Difficulty: {difficulty}
- Time Available: {available_time_minutes} mins
- Required Steps: {step_count}
- Preferred Blocks: {preferred_blocks}
- Color Order: {spread_colors}
{objective_text}

# OBJECTIVE:
Generate exactly {step_count} instructional steps increasing in complexity.

# IMPORTANT:
- Avoid using the same skill repeatedly—especially "Identify" from the Green tier.
- Choose any skill from the correct color tier; for example, for Green use "eliminate", "extract", or "retrieve" instead of always "identify".
- Encourage diverse skill use across steps.
- If time/difficulty are high, we may start with harder colors
- Complexity level should be picked based on increasing order for each step context 
- Ensure that each step's allocated time falls within the correct range for its color.
- Time per step should match the complexity level and instructional demands.
- Use the **Program** (e.g., PYP) to guide the lesson structure and teaching style.
- If a **Learning Objective** is provided, align steps and skills with it.

# TIME CONSTRAINT (HARD RULE):
- The total estimated time for all steps combined MUST be ≤ {available_time_minutes} minutes.
- You must ensure this is strictly enforced by selecting colors that add up to ≤ {available_time_minutes}.
- Use lower time-per-step colors (e.g., Green or Blue) if the available time is very low (like 20 mins).
- You may skip Red or Orange if their minimum time violates the total time rule.
# Example: If available_time_minutes = 20 and step_count = 2, then each step must average ≤ 10 mins.


# SKILL VARIETY:
- For each color tier, randomly pick a different skill. Avoid repetition unless explicitly required.

# TIME PER STEP BY COLOR:
- Green → 8–12 minutes
- Blue → 13–17 minutes
- Yellow → 18–22 minutes
- Orange → 23–27 minutes
- Red → 30–40+ minutes

# BLOCK LOGIC:
- ["SayIt"] → all SayIt
- ["MapIt"] → all MapIt
- ["BuildIt"] → all BuildIt
- ["SayIt", "MapIt"] → SayIt then MapIt...
- ["SayIt", "BuildIt"] → SayIt then BuildIt...
- ["MapIt", "BuildIt"] → MapIt then BuildIt...
- [] → SayIt → MapIt → BuildIt
# BLOCK ASSIGNMENT LOGIC:
- Use blocks in this sequence:
- If preferred blocks are ["SayIt"], use SayIt for all steps.
- If preferred blocks are ["SayIt", "MapIt"], use SayIt for step 1, MapIt for step 2+.
- If preferred blocks are ["SayIt", "BuildIt"], use SayIt for step 1, BuildIt for the rest.
- If preferred blocks are ["MapIt", "BuildIt"], use MapIt for step 1, BuildIt for the rest.
- If no preference is given, use SayIt → MapIt → BuildIt pattern.

# SKILLS BY COLOR:
- Green: eliminate, extract, identify, retrieve
- Blue: categorise, compare, connect, rank, sequence
- Yellow: amplify, exemplify, explain, validate, verify
- Orange: adjective, adverbs, conjunction, prepositions, target vocabulary, verbs
- Red: combine, complete, designate, elaborate, generalise, generate questions, hypothesis, imagine, infer, integrate, judge, new perspective, summarize

# LEVELS:
- Green → Getting Started
- Blue → Organizing Ideas
- Yellow → Critical Thinking
- Orange → Communicating Understanding
- Red → Applying Knowledge
# Complexity Levels:
- Getting Started → "Simple, straightforward tasks with basic engagement."
- Thinking Harder → "Requires more detail, connections, or deeper thinking."
- Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."

# COMPLEXITY DESCRIPTIONS:
- Getting Started → "Simple, straightforward tasks with basic engagement."
- Thinking Harder → "Requires more detail, connections, or deeper thinking."
- Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."
# COMPLEXITY Level Deciding rules:
- Green → complexity_level: "Getting Started", complexity_level_description: "Simple, straightforward tasks with basic engagement."
- Blue,Yellow → complexity_level: "Thinking Harder", complexity_level_description: "Requires more detail, connections, or deeper thinking."
- Orange, Red → complexity_level: "Stretching Thinking", complexity_level_description: "Most challenging tasks requiring higher-order reasoning."

# RULES:
1. Follow color order: {spread_colors}
2. One matching skill per step
3. Respect time-per-color guidance
4. Blocks according to preferred logic
5. Use colors only from the exact order
6. Each step must include:
   - a clear title,
   - `complexity_level` from one of: Getting Started, Thinking Harder, Stretching Thinking (based on the color tier),
   - matching `complexity_level_description` exactly as provided.
7. Avoid skill repetition — choose a different skill per step unless variation is impossible.
8. Output strictly JSON

# OUTPUT FORMAT:
{{
  "lesson_id": "{lesson_id}",
  "topic": "{topic}",
  "subject": "{subject}",
  "curriculum": "{curriculum}",
  "grade": "{grade}",
  "difficulty": {difficulty},
  "available_time_minutes": {available_time_minutes},
  "steps": [
    {{
      "step": 1,
      "block": "SayIt",
      "color": "Green",
      "skill": "Retrieve",
      "complexity_level": "Getting Started",
      "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
      "title": "Retrieve basic facts."
    }}
  ]
}}

# EXAMPLES:
{json.dumps(EXAMPLES, indent=2)}
"""

    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": "You are a helpful curriculum lesson generator."},
            {"role": "user", "content": prompt}
        ]
    )

    content = response.choices[0].message.content.strip()

    if content.startswith("```json"):
        content = content[7:].strip("`").strip()
    elif content.startswith("```"):
        content = content.strip("`").strip()

    try:
        data = json.loads(content)

        
        def estimate_time_per_step(color: str) -> int:
            ranges = {
                "Green": (8, 12),
                "Blue": (13, 17),
                "Yellow": (18, 22),
                "Orange": (23, 27),
                "Red": (30, 40)
            }
            return ranges[color][0]  

        total_estimated = sum(estimate_time_per_step(step["color"]) for step in data["steps"])
        if total_estimated > available_time_minutes:
            raise ValueError(f"Generated steps exceed available time. Estimated: {total_estimated}, Allowed: {available_time_minutes}")

        return data

    except json.JSONDecodeError:
        raise ValueError(f"Failed to parse JSON:\n\n{content}")

        
async def generate_initial_lesson_manual(
    topic: str,
    subject: str,
    curriculum: str,
    grade: str,
    difficulty: float,
    available_time_minutes: int,
     step_count: int,
    preferred_blocks: list,
    manual_complexities: list,
    program: str,
    learning_objective: str = None
) -> dict:
    """
    First step for MANUAL flow.
    Uses same OpenAI client.
    """
    objective_text = f"- Learning Objective: {learning_objective}" if learning_objective else ""

    lesson_id = str(uuid.uuid4())

    prompt = f"""
# Manual Lesson Flow

Subject: {subject}
Curriculum: {curriculum}
Program: {program}
Grade: {grade}
Difficulty: {difficulty}
Time: {available_time_minutes} mins
Steps: {step_count}
Preferred Blocks: {preferred_blocks}
Manual Complexities: {manual_complexities}
{objective_text}

INSTRUCTIONS:
- Generate {step_count} steps.
- For each step, use preferred blocks in round robin.
- Each step MUST use the given manual_complexities list in order.
- For each step, choose a suitable skill.
- Output valid JSON ONLY.

OUTPUT FORMAT:
{{
  "lesson_id": "{lesson_id}",
  "steps": [
    {{
      "step": 1,
      "block": "SayIt",
      "skill": "Explain",
      "color": "Yellow",
      "complexity": "{manual_complexities[0]}",
      "title": "Explain basic ideas."
    }}
  ]
}}
    """

    response = client.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[
            {"role": "system", "content": "You are a lesson generator for manual flow."},
            {"role": "user", "content": prompt}
        ]
    )

    content = response.choices[0].message.content.strip()

    if content.startswith("```json"):
        content = content[7:].strip("`").strip()
    elif content.startswith("```"):
        content = content.strip("`").strip()

    try:
        data = json.loads(content)
        return data

    except json.JSONDecodeError:
        raise ValueError(f"Manual: Could not parse JSON:\n{content}")