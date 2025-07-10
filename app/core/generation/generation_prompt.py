def generation_prompt_fn(topic,subject,grade,curriculum,difficulty,available_time_minutes,step_count,preferred_blocks_input,preferred_block_pattern_str
                         ,skills_by_color_str,preferred_blocks_json):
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
    "available_time_minutes": 45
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
    return prompt