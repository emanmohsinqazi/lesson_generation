import os
import sys
import json
import uuid
from openai import OpenAI
from dotenv import load_dotenv


load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key)

def main():
    if len(sys.argv) < 6:
        print("Usage: python call_openai.py <topic> <grade_number> <difficulty> <step_count> <preferred_blocks_comma_separated>")
        sys.exit(1)

    topic = sys.argv[1]
    grade = sys.argv[2]
    difficulty = float(sys.argv[3])
    step_count = int(sys.argv[4])
    preferred_blocks = sys.argv[5].split(",")

    lesson_id = str(uuid.uuid4())

    
    if 0.0 <= difficulty <= 0.2:
        allowed_colors = ["Green"]
    elif 0.2 < difficulty <= 0.4:
        allowed_colors = ["Green", "Blue"]
    elif 0.4 < difficulty <= 0.6:
        allowed_colors = ["Blue", "Yellow"]
    elif 0.6 < difficulty <= 0.8:
        allowed_colors = ["Yellow", "Orange"]
    else:
        allowed_colors = ["Yellow", "Orange", "Red"]

    
    spread_colors = []
    if len(allowed_colors) == 1:
        spread_colors = [allowed_colors[0]] * step_count
    else:
        repeat = step_count // len(allowed_colors)
        remainder = step_count % len(allowed_colors)
        for color in allowed_colors:
            spread_colors += [color] * repeat
        spread_colors += allowed_colors[:remainder]
        spread_colors = spread_colors[:step_count]

    prompt = f"""
You are an expert curriculum designer.

Task:
Generate exactly {step_count} instructional steps for a learning activity. Each step must:
- Use the next preferred block in order.
- Assign color from this list (in this order): {spread_colors}
- Pick a matching skill from the color tier.
- Add color_level based on the color.
- Assign a complexity level and a short description.

Input:
- Topic: {topic}
- Grade: {grade}
- Difficulty: {difficulty}
- Step Count: {step_count}
- Preferred Blocks: {preferred_blocks}

Blocks:
- SayIt: Express or reflect ideas (speaking/writing)
- MapIt: Organize ideas visually or compare
- BuildIt: Apply knowledge through action or creation

Color → Color Level:
- Green: Getting Started
- Blue: Organizing Ideas
- Yellow: Critical Thinking
- Orange: Communicating Understanding
- Red: Applying Knowledge

Skills by Color:
- Green: eliminate, extract, identify, retrieve
- Blue: categorise, compare, connect, rank, sequence
- Yellow: amplify, exemplify, explain, validate, verify
- Orange: adjective, adverbs, conjunction, prepositions, target vocabulary, verbs
- Red: combine, complete, designate, elaborate, generalise, generate questions, hypothesis, imagine, infer, integrate, judge, new perspective, summarize

Complexity Levels:
- Getting Started → "Simple, straightforward tasks with basic engagement."
- Thinking Harder → "Requires more detail, connections, or deeper thinking."
- Stretching Thinking → "Most challenging tasks requiring higher-order reasoning."

Rules:
1. Use `preferred_blocks` in order. If block is too advanced for the grade, fallback to SayIt or MapIt.
2. Use colors only from this exact order: {spread_colors}
3. Use one skill per color only from the matching list.
4. Output must be clean JSON only. No markdown, no ```json block, no explanation.

Example:
Input:
- Topic: Photosynthesis
- Grade: 5
- Difficulty: 0.6
- Step Count: 3
- Preferred Blocks: ["SayIt", "MapIt", "BuildIt"]

Output:
{{
  "lesson_id": "example-123",
  "steps": [
    {{
      "step": 1,
      "block": "SayIt",
      "color": "Yellow",
      "color_level": "Critical Thinking",
      "skill": "Explain",
      "complexity_level": "Thinking Harder",
      "complexity_level_description": "Requires more detail, connections, or deeper thinking."
    }},
    {{
      "step": 2,
      "block": "MapIt",
      "color": "Orange",
      "color_level": "Communicating Understanding",
      "skill": "Adverbs",
      "complexity_level": "Stretching Thinking",
      "complexity_level_description": "Most challenging tasks requiring higher-order reasoning."
    }},
    {{
      "step": 3,
      "block": "BuildIt",
      "color": "Red",
      "color_level": "Applying Knowledge",
      "skill": "Integrate",
      "complexity_level": "Stretching Thinking",
      "complexity_level_description": "Most challenging tasks requiring higher-order reasoning."
    }}
  ]
}}

Output Format:
{{
  "lesson_id": "{lesson_id}",
  "steps": [
    {{
      "step": 1,
      "block": "SayIt",
      "color": "Green",
      "color_level": "Getting Started",
      "skill": "Identify",
      "complexity_level": "Getting Started",
      "complexity_level_description": "Simple, straightforward tasks with basic engagement."
    }},
    ...
  ]
}}
"""

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": "You are a helpful curriculum lesson generator."},
            {"role": "user", "content": prompt}
        ]
    )

    content = response.choices[0].message.content

    # ----
    if content.startswith("```json"):
        content = content.lstrip("```json").rstrip("```").strip()
    elif content.startswith("```"):
        content = content.lstrip("```").rstrip("```").strip()

    try:
        parsed = json.loads(content)
        print(json.dumps(parsed, indent=2))
    except json.JSONDecodeError:
        print(" JSON parse failed. Raw output below:")
        print(content)

if __name__ == "__main__":
    main()
