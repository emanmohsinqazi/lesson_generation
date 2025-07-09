import os
import json
import uuid
from openai import OpenAI
from dotenv import load_dotenv
from typing import Optional, Dict, Any

load_dotenv()
api_key = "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"
client = OpenAI(api_key=api_key)

def generate_lesson_plan(
    topic: str, 
    subject: str,
    grade: int, 
    difficulty: float, 
    step_count: int,
    available_time_minutes: int = 45,
    curriculum: str = "General",
    preferred_blocks_input: str = ""
) -> Optional[Dict[str, Any]]:
    """
    Generate a structured lesson plan using OpenAI
    
    Args:
        topic: The lesson topic
        subject: Subject area (Science, Math, English, etc.)
        grade: Grade level (1-12)
        difficulty: Difficulty level (0.0-1.0)
        step_count: Number of lesson steps (2-6)
        available_time_minutes: Total lesson time in minutes
        curriculum: Curriculum standard (e.g., "UK KS2", "NGSS")
        preferred_blocks_input: Comma-separated preferred blocks (optional)
    
    Returns:
        Dictionary containing lesson plan or None if generation fails
    """
    
    # Load skills data
    color_skills = _load_color_skills()
    skills_by_color_str = "\n".join([
        f"- {color}: {', '.join(skills)}" 
        for color, skills in color_skills.items()
    ])
    
    # Build the prompt - let OpenAI decide everything
    prompt = f"""
You are an expert curriculum designer using the Structural Learning Framework.

LESSON REQUIREMENTS:
- Topic: {topic}
- Subject: {subject}
- Grade: {grade}
- Curriculum: {curriculum}
- Difficulty Level: {difficulty} (0.0=very easy, 1.0=very challenging)
- Total Available Time: {available_time_minutes} minutes
- Required Steps: {step_count}
- Teacher's Block Preferences: {preferred_blocks_input if preferred_blocks_input.strip() else "None - you decide"}

YOUR TASK:
Create exactly {step_count} lesson steps. You must intelligently decide:
1. Which BLOCK type to use for each step
2. Which COLOR/cognitive level for each step  
3. Which SKILL from that color
4. How much time each step needs
5. The complexity level for each step
6. Learning objectives that build progressively

FRAMEWORK GUIDE:

BLOCKS (choose intelligently):
- SayIt: Discussion, explanation, verbal communication, reflection
- MapIt: Visual organization, graphic organizers, comparison, categorization
- BuildIt: Hands-on creation, application, problem-solving, construction

COLORS & COGNITIVE COMPLEXITY (choose intelligently - colors can repeat):
- Green (Getting Started): Foundation skills, prior knowledge, simple identification
- Blue (Organizing Ideas): Categorizing, comparing, sequencing, organizing information  
- Yellow (Critical Thinking): Analysis, evaluation, explanation with evidence
- Orange (Communicating Understanding): Language development, vocabulary, articulation
- Red (Applying Knowledge): Synthesis, creation, innovation, complex application

COGNITIVE PROGRESSION PRINCIPLES:
- Colors can and should repeat when pedagogically appropriate
- Progression should be easy → difficult, or easy-moderate not necessarily Green → Red. IT MUST DEPEND ON THE GRADE AND DIFFICULTY.
- Young learners (Grades 1-3) might use Green, Green, Blue progression
- Advanced learners might use Yellow, Yellow, Red or Blue, Red, Red
- Focus on appropriate cognitive challenge, not color variety

AVAILABLE SKILLS BY COLOR:
{skills_by_color_str}

COMPLEXITY LEVELS (choose based on grade + difficulty):
- Getting Started: Simple, clear tasks with high support
- Thinking Harder: Moderate challenge requiring connections and reasoning  
- Stretching Thinking: Advanced tasks requiring higher-order thinking

INTELLIGENT DECISION GUIDELINES:
- Consider grade level for appropriate challenge
- Use difficulty level to determine cognitive complexity
- Colors can repeat - focus on appropriate progression, not variety
- Ensure time estimates are realistic for the age group
- Create logical progression that builds understanding
- Consider subject-specific pedagogical approaches
- Balance different block types for engagement
- Make sure total time adds up to approximately {available_time_minutes} minutes

GRADE-SPECIFIC CONSIDERATIONS:
- Grades 1-3: Prefer SayIt and MapIt, simple language, concrete examples
- Grades 4-6: Can use all blocks, moderate complexity
- Grades 7-12: Can handle complex BuildIt activities and abstract thinking

TIME MANAGEMENT INTELLIGENCE:
- Shorter lessons (20-30 min): Focus on 1-2 key activities
- Standard lessons (40-50 min): Allow for 3-4 varied activities
- Longer lessons (60+ min): Can include complex BuildIt activities
- Consider setup/transition time between activities

OUTPUT REQUIREMENTS:
Return ONLY clean JSON (no markdown formatting):

{{
  "lesson_plan": [
    {{
      "step_number": 1,
      "block": "MapIt",
      "color": "Green", 
      "color_level": "Getting Started",
      "skill": "Identify",
      "complexity_level": "Getting Started",
      "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
      "estimated_minutes": 15,
      "learning_objective": "Students will identify and recognize key components of the water cycle",
      "activity_focus": "Foundation building through visual identification"
    }},
    {{
      "step_number": 2,
      "block": "SayIt",
      "color": "Blue",
      "color_level": "Organizing Ideas", 
      "skill": "Explain",
      "complexity_level": "Thinking Harder",
      "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
      "estimated_minutes": 20,
      "learning_objective": "Students will explain the relationships between different stages of the water cycle",
      "activity_focus": "Building understanding through structured discussion"
    }}
  ],
  "lesson_metadata": {{
    "total_estimated_time": 35,
    "cognitive_progression": ["Green", "Blue"],
    "cognitive_flow": "Foundation building → Organizing ideas",
    "block_variety": ["MapIt", "SayIt"],
    "difficulty_assessment": "Appropriate for grade level with moderate challenge",
    "pedagogical_approach": "Scaffolded learning building from concrete to abstract",
    "progression_notes": "Colors chosen for cognitive appropriateness, not variety"
  }}
}}

CRITICAL REQUIREMENTS:
1. Create exactly {step_count} steps
2. Make intelligent decisions about progression and timing
3. Ensure learning objectives build on each other
4. Choose skills that actually match the assigned color
5. Make complexity appropriate for Grade {grade} and difficulty {difficulty}
6. Ensure total time is reasonable for {available_time_minutes} minutes
7. Output clean JSON only (no ```json or ``` formatting)
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system", 
                    "content": "You are an expert curriculum designer. Return only clean JSON without any markdown formatting."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2500
        )
        
        content = response.choices[0].message.content
        
        # Clean JSON formatting if needed
        content = _clean_json_content(content)
        
        try:
            parsed = json.loads(content)
            
            # Add generation metadata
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
                    "preferences": preferred_blocks_input
                }
            }
            
            return parsed
            
        except json.JSONDecodeError as e:
            print(f"JSON parse failed: {e}")
            print("Raw output:")
            print(content)
            return None
            
    except Exception as e:
        print(f"Error calling OpenAI API: {e}")
        return None


def _load_color_skills() -> Dict[str, list]:
    """Load skills data from JSON file with fallback"""
    
    # Try to find the skills file
    possible_paths = [
        os.path.join("data", "skills", "color_skills.json"),
        os.path.join("..", "..", "..", "data", "skills", "color_skills.json"),
        os.path.join("color_skills.json")
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading skills from {path}: {e}")
    
    # Fallback color skills if file not found
    print("Using fallback skills data")
    return {
        "Green": ["Identify", "Retrieve", "Recognize", "Find", "Point Out", "Name", "List"],
        "Blue": ["Categorise", "Compare", "Sequence", "Rank", "Connect", "Organize", "Sort"],
        "Yellow": ["Explain", "Validate", "Exemplify", "Verify", "Amplify", "Analyze", "Evaluate"],
        "Orange": ["Target Vocabulary", "Verbs", "Adjectives", "Conjunctions", "Elaborate", "Articulate"],
        "Red": ["Hypothesise", "Judge", "Combine", "Imagine", "Integrate", "Create", "Design", "Innovate"]
    }


def _clean_json_content(content: str) -> str:
    """Clean JSON content from OpenAI response"""
    
    # Remove markdown formatting
    if content.startswith("```json"):
        content = content.removeprefix("```json").removesuffix("```").strip()
    elif content.startswith("```"):
        content = content.removeprefix("```").removesuffix("```").strip()
    
    # Remove any leading/trailing whitespace
    content = content.strip()
    
    return content


# Example usage and testing
if __name__ == "__main__":
    
    # print("=== Test 1: Elementary Science Lesson ===")
    # result1 = generate_lesson_plan(
    #     topic="Water Cycle",
    #     subject="Science", 
    #     grade=4,
    #     difficulty=0.4,
    #     step_count=3,
    #     available_time_minutes=45,
    #     curriculum="NGSS"
    # )
    
    # if result1:
    #     print(json.dumps(result1, indent=2))
    # else:
    #     print("Generation failed")
    
    # print("\n" + "="*50)
    # print("=== Test 2: High School Math with Time Constraint ===")
    # result2 = generate_lesson_plan(
    #     topic="Quadratic Functions",
    #     subject="Mathematics",
    #     grade=10,
    #     difficulty=0.7,
    #     step_count=2,
    #     available_time_minutes=60,
    #     preferred_blocks_input="MapIt, BuildIt"
    # )
    
    # if result2:
    #     print(json.dumps(result2, indent=2))
    # else:
    #     print("Generation failed")
    
    print("\n" + "="*50)
    print("=== Test 3: Elementary English ===")
    result3 = generate_lesson_plan(
        topic="Character Traits",
        subject="English Language Arts",
        grade=7,
        difficulty=0.9,
        step_count=3,
        available_time_minutes=20
    )
    
    if result3:
        print(json.dumps(result3, indent=2))
    else:
        print("Generation failed")import os
import json
import uuid
from openai import OpenAI
from dotenv import load_dotenv
from typing import Optional, Dict, Any

load_dotenv()
api_key = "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"
client = OpenAI(api_key=api_key)

def generate_lesson_plan(
    topic: str, 
    subject: str,
    grade: int, 
    difficulty: float, 
    step_count: int,
    available_time_minutes: int = 45,
    curriculum: str = "General",
    preferred_blocks_input: str = ""
) -> Optional[Dict[str, Any]]:
    """
    Generate a structured lesson plan using OpenAI
    
    Args:
        topic: The lesson topic
        subject: Subject area (Science, Math, English, etc.)
        grade: Grade level (1-12)
        difficulty: Difficulty level (0.0-1.0)
        step_count: Number of lesson steps (2-6)
        available_time_minutes: Total lesson time in minutes
        curriculum: Curriculum standard (e.g., "UK KS2", "NGSS")
        preferred_blocks_input: Comma-separated preferred blocks (optional)
    
    Returns:
        Dictionary containing lesson plan or None if generation fails
    """
    
    # Load skills data
    color_skills = _load_color_skills()
    skills_by_color_str = "\n".join([
        f"- {color}: {', '.join(skills)}" 
        for color, skills in color_skills.items()
    ])
    
    # Build the prompt - let OpenAI decide everything
    prompt = f"""
You are an expert curriculum designer using the Structural Learning Framework.

LESSON REQUIREMENTS:
- Topic: {topic}
- Subject: {subject}
- Grade: {grade}
- Curriculum: {curriculum}
- Difficulty Level: {difficulty} (0.0=very easy, 1.0=very challenging)
- Total Available Time: {available_time_minutes} minutes
- Required Steps: {step_count}
- Teacher's Block Preferences: {preferred_blocks_input if preferred_blocks_input.strip() else "None - you decide"}

YOUR TASK:
Create exactly {step_count} lesson steps. You must intelligently decide:
1. Which BLOCK type to use for each step
2. Which COLOR/cognitive level for each step  
3. Which SKILL from that color
4. How much time each step needs
5. The complexity level for each step
6. Learning objectives that build progressively

FRAMEWORK GUIDE:

BLOCKS (choose intelligently):
- SayIt: Discussion, explanation, verbal communication, reflection
- MapIt: Visual organization, graphic organizers, comparison, categorization
- BuildIt: Hands-on creation, application, problem-solving, construction

COLORS & COGNITIVE COMPLEXITY (choose intelligently - colors can repeat):
- Green (Getting Started): Foundation skills, prior knowledge, simple identification
- Blue (Organizing Ideas): Categorizing, comparing, sequencing, organizing information  
- Yellow (Critical Thinking): Analysis, evaluation, explanation with evidence
- Orange (Communicating Understanding): Language development, vocabulary, articulation
- Red (Applying Knowledge): Synthesis, creation, innovation, complex application

COGNITIVE PROGRESSION PRINCIPLES:
- Colors can and should repeat when pedagogically appropriate
- Progression should be easy → difficult, or easy-moderate not necessarily Green → Red. IT MUST DEPEND ON THE GRADE AND DIFFICULTY.
- Young learners (Grades 1-3) might use Green, Green, Blue progression
- Advanced learners might use Yellow, Yellow, Red or Blue, Red, Red
- Focus on appropriate cognitive challenge, not color variety

AVAILABLE SKILLS BY COLOR:
{skills_by_color_str}

COMPLEXITY LEVELS (choose based on grade + difficulty):
- Getting Started: Simple, clear tasks with high support
- Thinking Harder: Moderate challenge requiring connections and reasoning  
- Stretching Thinking: Advanced tasks requiring higher-order thinking

INTELLIGENT DECISION GUIDELINES:
- Consider grade level for appropriate challenge
- Use difficulty level to determine cognitive complexity
- Colors can repeat - focus on appropriate progression, not variety
- Ensure time estimates are realistic for the age group
- Create logical progression that builds understanding
- Consider subject-specific pedagogical approaches
- Balance different block types for engagement
- Make sure total time adds up to approximately {available_time_minutes} minutes

GRADE-SPECIFIC CONSIDERATIONS:
- Grades 1-3: Prefer SayIt and MapIt, simple language, concrete examples
- Grades 4-6: Can use all blocks, moderate complexity
- Grades 7-12: Can handle complex BuildIt activities and abstract thinking

TIME MANAGEMENT INTELLIGENCE:
- Shorter lessons (20-30 min): Focus on 1-2 key activities
- Standard lessons (40-50 min): Allow for 3-4 varied activities
- Longer lessons (60+ min): Can include complex BuildIt activities
- Consider setup/transition time between activities

OUTPUT REQUIREMENTS:
Return ONLY clean JSON (no markdown formatting):

{{
  "lesson_plan": [
    {{
      "step_number": 1,
      "block": "MapIt",
      "color": "Green", 
      "color_level": "Getting Started",
      "skill": "Identify",
      "complexity_level": "Getting Started",
      "complexity_level_description": "Simple, straightforward tasks with basic engagement.",
      "estimated_minutes": 15,
      "learning_objective": "Students will identify and recognize key components of the water cycle",
      "activity_focus": "Foundation building through visual identification"
    }},
    {{
      "step_number": 2,
      "block": "SayIt",
      "color": "Blue",
      "color_level": "Organizing Ideas", 
      "skill": "Explain",
      "complexity_level": "Thinking Harder",
      "complexity_level_description": "Requires more detail, connections, or deeper thinking.",
      "estimated_minutes": 20,
      "learning_objective": "Students will explain the relationships between different stages of the water cycle",
      "activity_focus": "Building understanding through structured discussion"
    }}
  ],
  "lesson_metadata": {{
    "total_estimated_time": 35,
    "cognitive_progression": ["Green", "Blue"],
    "cognitive_flow": "Foundation building → Organizing ideas",
    "block_variety": ["MapIt", "SayIt"],
    "difficulty_assessment": "Appropriate for grade level with moderate challenge",
    "pedagogical_approach": "Scaffolded learning building from concrete to abstract",
    "progression_notes": "Colors chosen for cognitive appropriateness, not variety"
  }}
}}

CRITICAL REQUIREMENTS:
1. Create exactly {step_count} steps
2. Make intelligent decisions about progression and timing
3. Ensure learning objectives build on each other
4. Choose skills that actually match the assigned color
5. Make complexity appropriate for Grade {grade} and difficulty {difficulty}
6. Ensure total time is reasonable for {available_time_minutes} minutes
7. Output clean JSON only (no ```json or ``` formatting)
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system", 
                    "content": "You are an expert curriculum designer. Return only clean JSON without any markdown formatting."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2500
        )
        
        content = response.choices[0].message.content
        
        # Clean JSON formatting if needed
        content = _clean_json_content(content)
        
        try:
            parsed = json.loads(content)
            
            # Add generation metadata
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
                    "preferences": preferred_blocks_input
                }
            }
            
            return parsed
            
        except json.JSONDecodeError as e:
            print(f"JSON parse failed: {e}")
            print("Raw output:")
            print(content)
            return None
            
    except Exception as e:
        print(f"Error calling OpenAI API: {e}")
        return None


def _load_color_skills() -> Dict[str, list]:
    """Load skills data from JSON file with fallback"""
    
    # Try to find the skills file
    possible_paths = [
        os.path.join("data", "skills", "color_skills.json"),
        os.path.join("..", "..", "..", "data", "skills", "color_skills.json"),
        os.path.join("color_skills.json")
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading skills from {path}: {e}")
    
    # Fallback color skills if file not found
    print("Using fallback skills data")
    return {
        "Green": ["Identify", "Retrieve", "Recognize", "Find", "Point Out", "Name", "List"],
        "Blue": ["Categorise", "Compare", "Sequence", "Rank", "Connect", "Organize", "Sort"],
        "Yellow": ["Explain", "Validate", "Exemplify", "Verify", "Amplify", "Analyze", "Evaluate"],
        "Orange": ["Target Vocabulary", "Verbs", "Adjectives", "Conjunctions", "Elaborate", "Articulate"],
        "Red": ["Hypothesise", "Judge", "Combine", "Imagine", "Integrate", "Create", "Design", "Innovate"]
    }


def _clean_json_content(content: str) -> str:
    """Clean JSON content from OpenAI response"""
    
    # Remove markdown formatting
    if content.startswith("```json"):
        content = content.removeprefix("```json").removesuffix("```").strip()
    elif content.startswith("```"):
        content = content.removeprefix("```").removesuffix("```").strip()
    
    # Remove any leading/trailing whitespace
    content = content.strip()
    
    return content


# Example usage and testing
if __name__ == "__main__":
    
    # print("=== Test 1: Elementary Science Lesson ===")
    # result1 = generate_lesson_plan(
    #     topic="Water Cycle",
    #     subject="Science", 
    #     grade=4,
    #     difficulty=0.4,
    #     step_count=3,
    #     available_time_minutes=45,
    #     curriculum="NGSS"
    # )
    
    # if result1:
    #     print(json.dumps(result1, indent=2))
    # else:
    #     print("Generation failed")
    
    # print("\n" + "="*50)
    # print("=== Test 2: High School Math with Time Constraint ===")
    # result2 = generate_lesson_plan(
    #     topic="Quadratic Functions",
    #     subject="Mathematics",
    #     grade=10,
    #     difficulty=0.7,
    #     step_count=2,
    #     available_time_minutes=60,
    #     preferred_blocks_input="MapIt, BuildIt"
    # )
    
    # if result2:
    #     print(json.dumps(result2, indent=2))
    # else:
    #     print("Generation failed")
    
    print("\n" + "="*50)
    print("=== Test 3: Elementary English ===")
    result3 = generate_lesson_plan(
        topic="Character Traits",
        subject="English Language Arts",
        grade=7,
        difficulty=0.9,
        step_count=3,
        available_time_minutes=20
    )
    
    if result3:
        print(json.dumps(result3, indent=2))
    else:
        print("Generation failed")