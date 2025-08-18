import json
from openai import OpenAI
import logging
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)
logger = logging.getLogger(__name__)

def generate_learning_objective(lesson_title: str, topic: str, subject: str, grade: int, curriculum: str) -> str:
    """
    Generate a learning objective based on lesson details using OpenAI.
    """
    try:
        prompt = f"""
Generate a clear, specific, and measurable learning objective for this lesson:

Lesson Title: {lesson_title}
Topic: {topic}
Subject: {subject}
Grade: {grade}
Curriculum: {curriculum}

The learning objective should:
- Start with "Students will be able to..."
- Be specific and measurable
- Use action verbs (analyze, evaluate, create, identify, explain, etc.)
- Be appropriate for grade {grade}
- Focus on the key learning outcome for "{topic}"

Return ONLY the learning objective text, nothing else.
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an expert educational objective writer."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=100
        )
        
        objective = response.choices[0].message.content.strip()
        return objective if objective else f"Students will be able to understand {topic}."
        
    except Exception as e:
        logger.error(f"Error generating learning objective: {e}")
        return f"Students will be able to understand {topic}."