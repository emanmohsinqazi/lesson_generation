# import os
# import json
# import uuid
# from openai import OpenAI
# from dotenv import load_dotenv

# load_dotenv()
# api_key = os.getenv("OPENAI_API_KEY")
# client = OpenAI(api_key=api_key)

# def main():
    
#     topic = "Photosynthesis"
#     grade = "5"
#     difficulty = 0.9
#     step_count = 4
#     preferred_blocks = ["SayIt", "MapIt", "BuildIt"]

    
#     subject = "Science"
#     curriculum = "UK KS2"

#     available_time_minutes = 45

    
#     allowed_colors_in_prompt = ["Green", "Blue", "Yellow", "Orange", "Red"]

    
#     spread_colors = []
#     if len(allowed_colors_in_prompt) == 1:
#         spread_colors = [allowed_colors_in_prompt[0]] * step_count
#     else:
#         repeat = step_count // len(allowed_colors_in_prompt)
#         remainder = step_count % len(allowed_colors_in_prompt)
#         for color in allowed_colors_in_prompt:
#             spread_colors += [color] * repeat
#         spread_colors += allowed_colors_in_prompt[:remainder]
#         spread_colors = spread_colors[:step_count]

#     preferred_block_pattern_str = ", ".join(preferred_blocks)

#     lesson_id = str(uuid.uuid4())

#     prompt = f"""
# You are an expert curriculum designer.

# LESSON REQUIREMENTS:
# - Topic: {topic}
# - Subject: {subject}
# - Curriculum: {curriculum}
# - Grade: {grade}
# - Difficulty Level: {difficulty} (0.0 = very easy, 1.0 = very challenging)
# - Total Available Time: {available_time_minutes} minutes
# - Required Steps: {step_count}
# - Preferred Blocks: {preferred_blocks}
# - Allowed Colors: ["Green", "Blue", "Yellow", "Orange", "Red"]

# Task:
# Generate exactly {step_count} instructional steps for a learning activity.

# Each step must:
# - Use the next preferred block in order.
# - Assign a color from this list (in this order)Based on time available : {spread_colors}
# - Pick a matching skill from the color tier.
# - Add color_level based on the color.
# - Assign a complexity level and a short description.

# IMPORTANT:
#  Colors must be assigned in increasing order of difficulty.
#  This means steps should progress from simpler levels (Green) to harder levels (Red).
#  Align each step’s color and skill to match this increasing difficulty.
#  The complexity level must align with the assigned color:
#   - Green: Getting Started
#   - Blue: Organizing Ideas
#   - Yellow: Critical Thinking
#   - Orange: Communicating Understanding
#   - Red: Applying Knowledge

# Blocks:
# - SayIt: Express or reflect ideas (speaking/writing)
# - MapIt: Organize ideas visually or compare
# - BuildIt: Apply knowledge through action or creation

# BLOCK ASSIGNMENT LOGIC:
# - Use blocks in this sequence: {preferred_block_pattern_str}
# - If preferred blocks are ["SayIt"], use SayIt for all steps.
# - If preferred blocks are ["SayIt", "MapIt"], use SayIt for step 1, MapIt for step 2+.
# - If preferred blocks are ["SayIt", "BuildIt"], use SayIt for step 1, BuildIt for the rest.
# - If no preference is given, use SayIt → MapIt → BuildIt pattern.

# Color → Color Level:
# - Green: Getting Started
# - Blue: Organizing Ideas
# - Yellow: Critical Thinking
# - Orange: Communicating Understanding
# - Red: Applying Knowledge

# Skills by Color:
# - Green: eliminate, extract, identify, retrieve
# - Blue: categorise, compare, connect, rank, sequence
# - Yellow: amplify, exemplify, explain, validate, verify
# - Orange: adjective, adverbs, conjunction, prepositions, target vocabulary, verbs
# - Red: combine, complete, designate, elaborate, generalise, generate questions, hypothesis, imagine, infer, integrate, judge, new perspective, summarize

# Complexity Levels:
# - Getting Started → "Simple, straightforward tasks with basic engagement."
# - Thinking Harder → "Requires more detail, connections, or deeper thinking."
# - Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."

# Rules:
# 1. Use `preferred_blocks` in order. If too advanced, fallback to SayIt or MapIt.
# 2. Use colors only in this exact increasing order: {spread_colors}
# 3. Use one skill per color only from its list.
# 4. Based on Time constraint assign activity to each step means based on time assign Skill and color
# e.g if time is just 20 minutes and difficuilty is 0.9 and we have step count=3  we will start with green blue and then we
# can assume we have 10 minutes to solve activity of step 3 so we can orange if time was 15 minutes than 
# we can say we could have return green blue yellow 5 minutes for each step.
# 5. Output must be clean JSON only. No markdown, no ```json block, no explanation.

# Output Format:
# {{
#   "lesson_id": "{lesson_id}",
#   "steps": [
#     {{
#       "step": 1,
#       "block": "SayIt",
#       "color": "Green",
#       "color_level": "Getting Started",
#       "skill": "Identify",
#       "complexity_level": "Getting Started",
#       "complexity_level_description": "Simple, straightforward tasks with basic engagement."
#     }},
#     ...
#   ]
# }}
# """

#     response = client.chat.completions.create(
#         model="gpt-4o",
#         messages=[
#             {"role": "system", "content": "You are a helpful curriculum lesson generator."},
#             {"role": "user", "content": prompt}
#         ]
#     )

#     content = response.choices[0].message.content

#     if content.startswith("```json"):
#         content = content.lstrip("```json").rstrip("```").strip()
#     elif content.startswith("```"):
#         content = content.lstrip("```").rstrip("```").strip()

#     try:
#         parsed = json.loads(content)
#         print(json.dumps(parsed, indent=2))
#     except json.JSONDecodeError:
#         print("JSON parse failed. Raw output below:")
#         print(content)

# if __name__ == "__main__":
#     main()
# import os
# import json
# import uuid
# from openai import OpenAI
# from dotenv import load_dotenv

# # Import the enrichment function
# from enrich_steps import enrich_steps

# load_dotenv()
# api_key = os.getenv("OPENAI_API_KEY")
# client = OpenAI(api_key=api_key)

# def main():
#     topic = "Photosynthesis"
#     grade = "5"
#     difficulty = 0.9
#     step_count = 4
#     preferred_blocks = ["SayIt", "MapIt", "BuildIt"]

#     subject = "Science"
#     curriculum = "UK KS2"
#     available_time_minutes = 45

#     allowed_colors_in_prompt = ["Green", "Blue", "Yellow", "Orange", "Red"]

#     spread_colors = []
#     if len(allowed_colors_in_prompt) == 1:
#         spread_colors = [allowed_colors_in_prompt[0]] * step_count
#     else:
#         repeat = step_count // len(allowed_colors_in_prompt)
#         remainder = step_count % len(allowed_colors_in_prompt)
#         for color in allowed_colors_in_prompt:
#             spread_colors += [color] * repeat
#         spread_colors += allowed_colors_in_prompt[:remainder]
#         spread_colors = spread_colors[:step_count]

#     preferred_block_pattern_str = ", ".join(preferred_blocks)
#     lesson_id = str(uuid.uuid4())

#     prompt = f"""
# You are an expert curriculum designer.

# LESSON REQUIREMENTS:
# - Topic: {topic}
# - Subject: {subject}
# - Curriculum: {curriculum}
# - Grade: {grade}
# - Difficulty Level: {difficulty} (0.0 = very easy, 1.0 = very challenging)
# - Total Available Time: {available_time_minutes} minutes
# - Required Steps: {step_count}
# - Preferred Blocks: {preferred_blocks}
# - Allowed Colors: ["Green", "Blue", "Yellow", "Orange", "Red"]

# Task:
# Generate exactly {step_count} instructional steps for a learning activity.

# Each step must:
# - Use the next preferred block in order.
# - Assign a color from this list (in this order) based on time available: {spread_colors}
# - Pick a matching skill from the color tier.
# - Add color_level based on the color.
# - Assign a complexity level and a short description.

# IMPORTANT:
#  Colors must be assigned in increasing order of difficulty.
#  This means steps should progress from simpler levels (Green) to harder levels (Red).
#  Align each step’s color and skill to match this increasing difficulty.
#  The complexity level must align with the assigned color:
#   - Green: Getting Started
#   - Blue: Organizing Ideas
#   - Yellow: Critical Thinking
#   - Orange: Communicating Understanding
#   - Red: Applying Knowledge

# Blocks:
# - SayIt: Express or reflect ideas (speaking/writing)
# - MapIt: Organize ideas visually or compare
# - BuildIt: Apply knowledge through action or creation

# BLOCK ASSIGNMENT LOGIC:
# - Use blocks in this sequence: {preferred_block_pattern_str}
# - If preferred blocks are ["SayIt"], use SayIt for all steps.
# - If preferred blocks are ["SayIt", "MapIt"], use SayIt for step 1, MapIt for step 2+.
# - If preferred blocks are ["SayIt", "BuildIt"], use SayIt for step 1, BuildIt for the rest.
# - If no preference is given, use SayIt → MapIt → BuildIt pattern.

# Color → Color Level:
# - Green: Getting Started
# - Blue: Organizing Ideas
# - Yellow: Critical Thinking
# - Orange: Communicating Understanding
# - Red: Applying Knowledge

# Skills by Color:
# - Green: eliminate, extract, identify, retrieve
# - Blue: categorise, compare, connect, rank, sequence
# - Yellow: amplify, exemplify, explain, validate, verify
# - Orange: adjective, adverbs, conjunction, prepositions, target vocabulary, verbs
# - Red: combine, complete, designate, elaborate, generalise, generate questions, hypothesis, imagine, infer, integrate, judge, new perspective, summarize

# Complexity Levels:
# - Getting Started → "Simple, straightforward tasks with basic engagement."
# - Thinking Harder → "Requires more detail, connections, or deeper thinking."
# - Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."

# Rules:
# 1. Use `preferred_blocks` in order. If too advanced, fallback to SayIt or MapIt.
# 2. Use colors only in this exact increasing order: {spread_colors}
# 3. Use one skill per color only from its list.
# 4. Based on Time constraint assign activity to each step.
# 5. Output must be clean JSON only. No markdown, no ```json block, no explanation.

# Output Format:
# {{
#   "lesson_id": "{lesson_id}",
#   "steps": [
#     {{
#       "step": 1,
#       "block": "SayIt",
#       "color": "Green",
#       "color_level": "Getting Started",
#       "skill": "Identify",
#       "complexity_level": "Getting Started",
#       "complexity_level_description": "Simple, straightforward tasks with basic engagement."
#     }},
#     ...
#   ]
# }}
# """

#     response = client.chat.completions.create(
#         model="gpt-4o",
#         messages=[
#             {"role": "system", "content": "You are a helpful curriculum lesson generator."},
#             {"role": "user", "content": prompt}
#         ]
#     )

#     content = response.choices[0].message.content.strip()

#     if content.startswith("```json"):
#         content = content.lstrip("```json").rstrip("```").strip()
#     elif content.startswith("```"):
#         content = content.lstrip("```").rstrip("```").strip()

#     try:
#         parsed = json.loads(content)
#         print("\n Raw OpenAI lesson output:")
#         print(json.dumps(parsed, indent=2))

#         #  Extract color + skill for enrichment
#         skill_block_list = []
#         for step in parsed["steps"]:
#             skill_block_list.append({
#                 "step": step["step"],
#                 "skill": step["skill"],
#                 "color": step["color"]
#             })

#         #  Call enrichment with color + skill only
#         enrich_steps(skill_block_list)

#     except json.JSONDecodeError:
#         print(" JSON parse failed. Raw output below:")
#         print(content)

# if __name__ == "__main__":
#     main()
# import os
# import json
# import uuid
# from openai import OpenAI
# from dotenv import load_dotenv

# # Load environment variables
# load_dotenv()
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# def generate_initial_lesson(
#     topic: str,
#     subject: str,
#     curriculum: str,
#     grade: str,
#     difficulty: float,
#     available_time_minutes: int,
#     step_count: int,
#     preferred_blocks: list
# ) -> dict:
#     allowed_colors = ["Green", "Blue", "Yellow", "Orange", "Red"]
#     lesson_id = str(uuid.uuid4())

#     # Spread colors based on difficulty and time
#     spread_colors = []
#     if available_time_minutes > 120:
#         spread_colors = ["Yellow", "Orange", "Red"] * ((step_count // 3) + 1)
#     elif difficulty < 0.4 and available_time_minutes >= 60:
#         spread_colors = ["Yellow", "Orange", "Red"] * ((step_count // 3) + 1)
#     else:
#         repeat = step_count // len(allowed_colors)
#         remainder = step_count % len(allowed_colors)
#         spread_colors.extend(allowed_colors * repeat)
#         spread_colors.extend(allowed_colors[:remainder])
#     spread_colors = spread_colors[:step_count]

#     preferred_block_pattern_str = ", ".join(preferred_blocks)

#     EXAMPLES = {
#         "examples": [
#             {
#                 "input": {
#                     "topic": "Weather Patterns",
#                     "subject": "Geography",
#                     "curriculum": "UK KS2",
#                     "grade": "5",
#                     "difficulty": 0.3,
#                     "available_time_minutes": 60,
#                     "step_count": 3,
#                     "preferred_blocks": ["SayIt", "MapIt"]
#                 },
#                 "expected_output": {
#                     "steps": [
#                         {
#                             "step": 1,
#                             "block": "SayIt",
#                             "color": "Green",
#                             "skill": "Retrieve",
#                             "color_level": "Getting Started",
#                             "complexity_level": "Getting Started",
#                             "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
#                             "title": "Share what you know about weather."
#                         },
#                         {
#                             "step": 2,
#                             "block": "MapIt",
#                             "color": "Blue",
#                             "skill": "Compare",
#                             "color_level": "Organizing Ideas",
#                             "complexity_level": "Thinking Harder",
#                             "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
#                             "title": "Map weather differences."
#                         },
#                         {
#                             "step": 3,
#                             "block": "MapIt",
#                             "color": "Yellow",
#                             "skill": "Explain",
#                             "color_level": "Critical Thinking",
#                             "complexity_level": "Stretching Thinking",
#                             "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
#                             "title": "Explain how patterns form."
#                         }
#                     ]
#                 }
#             },
#             {
#                 "input": {
#                     "topic": "Construction Projects",
#                     "subject": "Design Tech",
#                     "curriculum": "UK KS2",
#                     "grade": "7",
#                     "difficulty": 0.7,
#                     "available_time_minutes": 200,
#                     "step_count": 4,
#                     "preferred_blocks": ["BuildIt"]
#                 },
#                 "expected_output": {
#                     "steps": [
#                         {
#                             "step": 1,
#                             "block": "BuildIt",
#                             "color": "Yellow",
#                             "skill": "Explain",
#                             "color_level": "Critical Thinking",
#                             "complexity_level": "Stretching Thinking",
#                             "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
#                             "title": "Explain construction ideas."
#                         },
#                         {
#                             "step": 2,
#                             "block": "BuildIt",
#                             "color": "Orange",
#                             "skill": "Adverbs",
#                             "color_level": "Communicating Understanding",
#                             "complexity_level": "Stretching Thinking",
#                             "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
#                             "title": "Use adverbs in blueprints."
#                         },
#                         {
#                             "step": 3,
#                             "block": "BuildIt",
#                             "color": "Orange",
#                             "skill": "Prepositions",
#                             "color_level": "Communicating Understanding",
#                             "complexity_level": "Stretching Thinking",
#                             "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
#                             "title": "Add prepositions to designs."
#                         },
#                         {
#                             "step": 4,
#                             "block": "BuildIt",
#                             "color": "Red",
#                             "skill": "Integrate",
#                             "color_level": "Applying Knowledge",
#                             "complexity_level": "Stretching Thinking",
#                             "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
#                             "title": "Integrate all project elements."
#                         }
#                     ]
#                 }
#             }
#         ]
#     }

#     prompt = f"""
# # You are an expert curriculum designer.

# # LESSON SPECIFICATIONS:
# - Topic: {topic}
# - Subject: {subject}
# - Curriculum: {curriculum}
# - Grade: {grade}
# - Difficulty: {difficulty} (0.0 = very easy, 1.0 = very challenging)
# - Available Time: {available_time_minutes} minutes
# - Required Steps: {step_count}
# - Preferred Blocks: {preferred_blocks}
# - Color Progression: {spread_colors}

# # OBJECTIVE:
# Generate exactly {step_count} instructional steps in increasing order of complexity.

# Each step must:
# - Match the correct instructional block according to the provided logic.
# - Assign a color in the given order ({spread_colors}).
# - Pick a skill that matches the color.
# - Assign a `color_level` and `complexity_level` consistent with the chosen color,`complexity_level` should be picked based on context for each step.
# - Include a student-friendly title.
# - Use correct time estimates based on color.

# # BLOCK DEFINITIONS:
# - SayIt → Expressing or articulating thoughts orally or in writing.
# - MapIt → Structuring, organizing or comparing visually (e.g. diagrams, maps, categories).
# - BuildIt → Applying knowledge via construction, creation, or demonstration.

# # BLOCK LOGIC RULES:
# - ["SayIt"] → use "SayIt" for all steps.
# - ["MapIt"] → use "MapIt" for all steps.
# - ["BuildIt"] → use "BuildIt" for all steps.
# - ["SayIt", "MapIt"] → first "SayIt", rest "MapIt".
# - ["SayIt", "BuildIt"] → first "SayIt", rest "BuildIt".
# - ["MapIt", "BuildIt"] → first "MapIt", rest "BuildIt".
# - ["BuildIt","SayIt"] → first "SayIt", rest "BuildIt".
# - No preference → use rotating pattern: SayIt → MapIt → BuildIt...

# # TIME PER STEP BY COLOR:
# - Green → ~10 minutes
# - Blue → ~15 minutes
# - Yellow → ~20 minutes
# - Orange → ~25 minutes
# - Red → ~30+ minutes

# # COLOR → LEVEL:
# - Green → Getting Started
# - Blue → Organizing Ideas
# - Yellow → Critical Thinking
# - Orange → Communicating Understanding
# - Red → Applying Knowledge

# # SKILLS BY COLOR:
# - Green: eliminate, extract, identify, retrieve
# - Blue: categorise, compare, connect, rank, sequence
# - Yellow: amplify, exemplify, explain, validate, verify
# - Orange: adjective, adverbs, conjunction, prepositions, target vocabulary, verbs
# - Red: combine, complete, designate, elaborate, generalise, generate questions, hypothesis, imagine, infer, integrate, judge, new perspective, summarize

# # COMPLEXITY DESCRIPTIONS:
# - Getting Started: "Simple, straightforward tasks with basic engagement."
# - Thinking Harder: "Requires more detail, connections, or deeper thinking."
# - Stretching Thinking: "Most challenging tasks requiring higher-order reasoning."

# # RULES:
# 1. Use colors only in this exact order: {spread_colors}
# 2. One skill per step, from the matching color tier.
# 3. Blocks must follow the preferred_blocks logic.
# 4. Title must explain clearly what students do.
# 5. Skill and color must be choosen based on difcicuilty for each step.
# 6. If dificuilty and Grade is high order color must be chossen .
# 7. Dont always have to start with Green -> identify we can start with other skill based on context.
# 8. Output strictly JSON (no markdown, no notes, no explanations).

# # OUTPUT FORMAT:
# {{
#   "lesson_id": "{lesson_id}",
#   "topic": "{topic}",
#   "subject": "{subject}",
#   "curriculum": "{curriculum}",
#   "grade": "{grade}",
#   "difficulty": {difficulty},
#   "available_time_minutes": {available_time_minutes},
#   "steps": [
#     {{
#       "step": 1,
#       "block": "...",
#       "color": "...",
#       "skill": "...",
#       "color_level": "...",
#       "complexity_level": "...",
#       "complexity_level_description": "...",
#       "title": "..."
#     }}
#   ]
# }}

# # EXAMPLES:
# {json.dumps(EXAMPLES, indent=2)}
# """

#     response = client.chat.completions.create(
#         model="gpt-4o",
#         messages=[
#             {"role": "system", "content": "You are a helpful curriculum lesson generator."},
#             {"role": "user", "content": prompt}
#         ]
#     )

#     content = response.choices[0].message.content.strip()
#     if content.startswith("```json"):
#         content = content[7:].strip("`").strip()
#     elif content.startswith("```"):
#         content = content.strip("`").strip()

#     parsed = json.loads(content)
#     return parsed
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
    
    EXAMPLES = {
        "examples": [
    {
      "input": {
        "topic": "Weather Patterns",
        "subject": "Geography",
        "curriculum": "UK KS2",
        "grade": "5",
        "difficulty": 0.3,
        "available_time_minutes": 90,
        "step_count": 3,
        "preferred_blocks": ["SayIt", "MapIt"],
        "program": "Climate Awareness and Geography Essentials",
        "learning_objective": "Understand different types of weather and their seasonal impact."
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "SayIt",
            "color": "Green",
            "skill": "Retrieve",
            "complexity_level": "Getting Started",
            "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
            "title": "Retrieve common weather types."
          },
          {
            "step": 2,
            "block": "MapIt",
            "color": "Blue",
            "skill": "Compare",
            "complexity_level": "Thinking Harder",
            "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
            "title": "Compare weather in two cities."
          },
          {
            "step": 3,
            "block": "MapIt",
            "color": "Yellow",
            "skill": "Explain",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Explain how seasons affect weather patterns."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Construction Projects",
        "subject": "Design Tech",
        "curriculum": "UK KS2",
        "grade": "7",
        "difficulty": 0.75,
        "available_time_minutes": 100,
        "step_count": 4,
        "preferred_blocks": ["BuildIt"],
        "program": "Engineering and Design Fundamentals"
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "BuildIt",
            "color": "Yellow",
            "skill": "Validate",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Validate suitable construction materials."
          },
          {
            "step": 2,
            "block": "BuildIt",
            "color": "Yellow",
            "skill": "Explain",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Explain how your materials support the project goal."
          },
          {
            "step": 3,
            "block": "BuildIt",
            "color": "Orange",
            "skill": "Adverbs",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Use adverbs to describe design performance."
          },
          {
            "step": 4,
            "block": "BuildIt",
            "color": "Orange",
            "skill": "Conjunction",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Link design elements using conjunctions."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Water Cycle",
        "subject": "Science",
        "curriculum": "US NGSS",
        "grade": "4",
        "difficulty": 0.4,
        "available_time_minutes": 75,
        "step_count": 3,
        "preferred_blocks": ["SayIt"],
        "program": "Life Sciences - Environmental Systems",
        "learning_objective": "Students will be able to describe and sequence the stages of the water cycle."
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "SayIt",
            "color": "Green",
            "skill": "Retrieve",
            "complexity_level": "Getting Started",
            "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
            "title": "Retrieve the stages of the water cycle."
          },
          {
            "step": 2,
            "block": "SayIt",
            "color": "Blue",
            "skill": "Sequence",
            "complexity_level": "Thinking Harder",
            "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
            "title": "Sequence the stages in correct order."
          },
          {
            "step": 3,
            "block": "SayIt",
            "color": "Yellow",
            "skill": "Explain",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Explain why each stage is important."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Debate Skills",
        "subject": "English",
        "curriculum": "US Common Core",
        "grade": "9",
        "difficulty": 0.8,
        "available_time_minutes": 90,
        "step_count": 3,
        "preferred_blocks": ["SayIt", "BuildIt"],
        "program": "Communication & Rhetoric Skills"
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "SayIt",
            "color": "Yellow",
            "skill": "Validate",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Validate your position using supporting evidence."
          },
          {
            "step": 2,
            "block": "BuildIt",
            "color": "Orange",
            "skill": "Target vocabulary",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Use academic debate vocabulary."
          },
          {
            "step": 3,
            "block": "BuildIt",
            "color": "Orange",
            "skill": "Conjunction",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Use conjunctions to strengthen argument flow."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Solar System",
        "subject": "Science",
        "curriculum": "UK KS3",
        "grade": "6",
        "difficulty": 0.6,
        "available_time_minutes": 80,
        "step_count": 4,
        "preferred_blocks": ["MapIt"],
        "program": "Earth & Space Science Series"
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "MapIt",
            "color": "Green",
            "skill": "Extract",
            "complexity_level": "Getting Started",
            "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
            "title": "Extract planet names from a chart."
          },
          {
            "step": 2,
            "block": "MapIt",
            "color": "Blue",
            "skill": "Categorise",
            "complexity_level": "Thinking Harder",
            "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
            "title": "Categorise planets by size."
          },
          {
            "step": 3,
            "block": "MapIt",
            "color": "Yellow",
            "skill": "Explain",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Explain how gravity affects orbit."
          },
          {
            "step": 4,
            "block": "MapIt",
            "color": "Orange",
            "skill": "Target vocabulary",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Label diagrams using scientific terms."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Photosynthesis",
        "subject": "Biology",
        "curriculum": "UK KS4",
        "grade": "10",
        "difficulty": 0.9,
        "available_time_minutes": 120,
        "step_count": 5,
        "preferred_blocks": ["MapIt", "BuildIt"],
        "program": "Plant Biology Unit",
        "learning_objective": "Explain the inputs, processes, and outcomes of photosynthesis."
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "MapIt",
            "color": "Red",
            "skill": "Generate questions",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Generate questions about photosynthesis inputs."
          },
          {
            "step": 2,
            "block": "BuildIt",
            "color": "Red",
            "skill": "Imagine",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Imagine a world without photosynthesis."
          },
          {
            "step": 3,
            "block": "BuildIt",
            "color": "Red",
            "skill": "Integrate",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Integrate steps in a visual model."
          },
          {
            "step": 4,
            "block": "BuildIt",
            "color": "Red",
            "skill": "Judge",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Judge efficiency of the process."
          },
          {
            "step": 5,
            "block": "BuildIt",
            "color": "Red",
            "skill": "Summarize",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Summarize photosynthesis in your own words."
          }
        ]
      }
    },
    {
      "input": {
        "topic": "Digital Citizenship",
        "subject": "ICT",
        "curriculum": "US ISTE",
        "grade": "8",
        "difficulty": 0.5,
        "available_time_minutes": 60,
        "step_count": 3,
        "preferred_blocks": [],
        "program": "Digital Literacy & Ethics"
      },
      "expected_output": {
        "steps": [
          {
            "step": 1,
            "block": "SayIt",
            "color": "Green",
            "skill": "Retrieve",
            "complexity_level": "Getting Started",
            "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
            "title": "Retrieve safe online behaviors."
          },
          {
            "step": 2,
            "block": "MapIt",
            "color": "Blue",
            "skill": "Connect",
            "complexity_level": "Thinking Harder",
            "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
            "title": "Connect online actions to outcomes."
          },
          {
            "step": 3,
            "block": "BuildIt",
            "color": "Yellow",
            "skill": "Explain",
            "complexity_level": "Stretching Thinking",
            "complexity_level_description": "Most challenging tasks requiring higher-order reasoning.",
            "title": "Explain how to protect your identity online."
          }
        ]
      }
    }
  ]
}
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