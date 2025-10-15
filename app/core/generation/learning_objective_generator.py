import json
from openai import OpenAI
import logging
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)


def generate_learning_objective(
    lesson_title: str, 
    topic: str, 
    subject: str, 
    grade: str, 
    curriculum: str,
    teacher_goal: str = None,
    step_activities: list = None
) -> str:
    """
    Generate a clear, specific, and measurable learning objective based on lesson details.
    Uses Thinking Framework verbs to create structured objectives.
    
    Args:
        lesson_title: Title of the lesson
        topic: Main topic being taught
        subject: Subject area
        grade: Grade level
        curriculum: Curriculum standard
        teacher_goal: Optional rough goal from teacher
        step_activities: Optional list of step activities to extract verbs from
    
    Returns:
        Formatted learning objective(s)
    """
    try:
        # Build context for activities if provided
        activities_context = ""
        if step_activities and len(step_activities) > 0:
            activities_context = "\n\nLesson Activities:\n" + "\n".join([
                f"- {activity.get('title', '')}: {activity.get('description', '')}"
                for activity in step_activities
            ])
        
        teacher_goal_context = f"\n\nTeacher's Goal: {teacher_goal}" if teacher_goal else ""

        prompt = f"""
You are an expert educational objective writer specializing in the Thinking Framework approach.

Generate a clear, specific, and measurable learning objective for this lesson:

Lesson Title: {lesson_title}
Topic: {topic}
Subject: {subject}
Grade: {grade}
Curriculum: {curriculum}{teacher_goal_context}{activities_context}

THINKING FRAMEWORK VERBS:
Use these cognitive skill verbs to create precise, measurable objectives:

**FOUNDATIONAL SKILLS:**
- Identify: Recognize and name key components
- Extract: Pull out specific information
- Describe: Explain characteristics or features
- Recall: Remember and retrieve information

**ORGANIZATIONAL SKILLS:**
- Categorize: Group items by shared characteristics
- Classify: Sort into predefined groups
- Organize: Arrange in meaningful order
- Sequence: Put in logical or chronological order

**ANALYTICAL SKILLS:**
- Compare: Identify similarities and differences
- Contrast: Highlight differences
- Analyze: Break down into parts and examine
- Distinguish: Tell apart based on specific criteria

**EVALUATIVE SKILLS:**
- Evaluate: Judge quality or value
- Assess: Determine importance or effectiveness
- Prioritize: Rank by importance
- Eliminate: Remove less important options

**CREATIVE SKILLS:**
- Create: Make something new
- Design: Plan and construct
- Synthesize: Combine elements into coherent whole
- Generate: Produce ideas or solutions

**CONNECTIVE SKILLS:**
- Connect: Link concepts or ideas
- Relate: Show relationships between elements
- Apply: Use knowledge in new situations
- Transfer: Adapt learning to different contexts

OBJECTIVE FORMAT:
- Start with "Students will be able to..." or "Learners will..."
- Use ONE primary Thinking Framework verb
- Add a specific, measurable outcome
- Make it grade-appropriate for {grade}
- Focus on {topic}

EXAMPLES:

Example 1 (Poor):
"Students will understand healthy eating"

Example 1 (Good):
"Students will be able to categorize foods into different food groups and explain their nutritional functions"

Example 2 (Poor):
"Learn about fractions"

Example 2 (Good):
"Learners will compare fractions with different denominators using visual models and identify equivalent fractions"

Example 3 (Poor):
"Know about the water cycle"

Example 3 (Good):
"Students will be able to sequence the stages of the water cycle and explain how water transforms in each stage"

TASK:
Generate 1-3 learning objectives using Thinking Framework verbs that match the lesson activities.
If multiple objectives are needed, separate them with semicolons.

Return ONLY the learning objective text, nothing else.
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system", 
                    "content": "You are an expert educational objective writer specializing in cognitive skills and the Thinking Framework. You create specific, measurable objectives using precise action verbs."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=200
        )
        
        objective = response.choices[0].message.content.strip()
        
        # Validate the objective has a Thinking Framework verb
        thinking_verbs = [
            'identify', 'extract', 'describe', 'recall',
            'categorize', 'classify', 'organize', 'sequence',
            'compare', 'contrast', 'analyze', 'distinguish',
            'evaluate', 'assess', 'prioritize', 'eliminate',
            'create', 'design', 'synthesize', 'generate',
            'connect', 'relate', 'apply', 'transfer'
        ]
        
        objective_lower = objective.lower()
        has_thinking_verb = any(verb in objective_lower for verb in thinking_verbs)
        
        if not has_thinking_verb:
            logger.warning(f"Generated objective lacks Thinking Framework verb: {objective}")
            # Fallback with a thinking verb
            return f"Students will be able to identify and explain key concepts related to {topic}."
        
        logger.info(f"Generated learning objective with Thinking Framework verb: {objective}")
        return objective if objective else f"Students will be able to understand {topic}."
        
    except Exception as e:
        logger.error(f"Error generating learning objective: {e}")
        return f"Students will be able to identify and explain key concepts related to {topic}."


def generate_learning_objectives_from_steps(
    lesson_title: str,
    topic: str,
    subject: str,
    grade: str,
    curriculum: str,
    steps: list,
    teacher_goal: str = None
) -> str:
    """
    Generate learning objectives by analyzing lesson steps and their skills.
    
    Args:
        lesson_title: Title of the lesson
        topic: Main topic
        subject: Subject area
        grade: Grade level
        curriculum: Curriculum standard
        steps: List of lesson steps with skills
        teacher_goal: Optional teacher's rough goal
    
    Returns:
        Comprehensive learning objective(s)
    """
    try:
        # Extract skills and activities from steps
        step_activities = []
        skills_used = set()
        
        for step in steps:
            step_info = {
                'title': step.get('title', ''),
                'description': step.get('description', ''),
                'skill': step.get('skill', {}).get('name', '') if isinstance(step.get('skill'), dict) else ''
            }
            step_activities.append(step_info)
            
            if step_info['skill']:
                skills_used.add(step_info['skill'].lower())
        
        # Map common skills to Thinking Framework verbs
        skill_to_verb_mapping = {
            'extract': 'extract',
            'identify': 'identify',
            'categorize': 'categorize',
            'classify': 'classify',
            'sequence': 'sequence',
            'organize': 'organize',
            'compare': 'compare',
            'contrast': 'contrast',
            'analyze': 'analyze',
            'evaluate': 'evaluate',
            'create': 'create',
            'synthesize': 'synthesize',
            'connect': 'connect',
            'apply': 'apply',
        }
        
        # Build skills context
        skills_context = ""
        if skills_used:
            mapped_verbs = [skill_to_verb_mapping.get(skill, skill) for skill in skills_used]
            skills_context = f"\n\nSkills being practiced: {', '.join(mapped_verbs)}"
        
        return generate_learning_objective(
            lesson_title=lesson_title,
            topic=topic,
            subject=subject,
            grade=grade,
            curriculum=curriculum,
            teacher_goal=teacher_goal,
            step_activities=step_activities
        )
        
    except Exception as e:
        logger.error(f"Error generating objectives from steps: {e}")
        return f"Students will be able to identify and explain key concepts related to {topic}."


# Example usage for testing
if __name__ == "__main__":
    # Example 1: Simple objective
    obj1 = generate_learning_objective(
        lesson_title="Introduction to Healthy Eating",
        topic="nutrition and healthy diets",
        subject="Health",
        grade="Grade 4",
        curriculum="US Common Core",
        teacher_goal="I want learners to know how to create healthy diets and what healthy eating looks like"
    )
    print("Objective 1:", obj1)
    
    # Example 2: With step activities
    steps = [
        {
            'title': 'Sorting Food Groups',
            'description': 'Students categorize different foods into food groups',
            'skill': {'name': 'Categorize'}
        },
        {
            'title': 'Comparing Nutritional Values',
            'description': 'Students compare healthy vs unhealthy meal options',
            'skill': {'name': 'Compare'}
        }
    ]
    
    obj2 = generate_learning_objectives_from_steps(
        lesson_title="Healthy Eating Habits",
        topic="nutrition",
        subject="Health",
        grade="Grade 4",
        curriculum="US Common Core",
        steps=steps,
        teacher_goal="I want learners to know how to create healthy diets"
    )
    print("\nObjective 2:", obj2)