import random
import re
from typing import List, Set, Dict, Any, Optional
from openai import OpenAI
from fastapi.concurrency import run_in_threadpool

from app.utils.logging import get_logger
from app.config import settings

logger = get_logger(__name__)
client = OpenAI(api_key=settings.openai_api_key)


def extract_year_from_grade(grade: str) -> Optional[int]:
    """
    Extract year/grade number from grade string.
    Examples: 'Year 1', 'Grade 5', 'Year 7', 'Grade 10'
    """
    match = re.search(r'(\d+)', grade)
    if match:
        return int(match.group(1))
    return None


def get_keyword_complexity_level(grade: str) -> str:
    """
    Determine keyword complexity level based on year/grade group.
    
    Complexity scales:
    - Years 1-2: Simple, concrete words
    - Years 3-6: Intermediate vocabulary
    - Years 7+: Subject-specific terminology
    """
    year = extract_year_from_grade(grade)
    
    if year is None:
        logger.warning(f"Could not extract year from grade '{grade}', defaulting to intermediate complexity")
        return "intermediate"
    
    if year <= 2:
        return "simple"
    elif year <= 6:
        return "intermediate"
    else:  # year >= 7
        return "advanced"


def get_complexity_guidelines(complexity_level: str) -> str:
    """
    Get detailed guidelines for keyword generation based on complexity level.
    """
    guidelines = {
        "simple": """
        - Use basic, everyday words that young children (ages 5-7) understand
        - Focus on concrete, tangible concepts (things they can see, touch, or experience)
        - Avoid abstract terminology
        - Use single-syllable or simple two-syllable words when possible
        - Examples: "plant", "water", "grow", "animal", "color", "shape"
        """,
        "intermediate": """
        - Use age-appropriate vocabulary for children (ages 7-11)
        - Include some conceptual terms, but keep them accessible
        - Balance concrete and slightly abstract ideas
        - Use 2-3 syllable words commonly found in elementary texts
        - Examples: "photosynthesis", "habitat", "fraction", "equation", "ecosystem"
        """,
        "advanced": """
        - Use subject-specific academic terminology (ages 11+)
        - Include technical and specialized vocabulary
        - Focus on abstract concepts and complex ideas
        - Use multi-syllable words and discipline-specific jargon
        - Examples: "mitochondria", "polynomial", "Renaissance", "oxidation", "metaphor"
        """
    }
    return guidelines.get(complexity_level, guidelines["intermediate"])


def _get_keyword_definition_sync(keyword: str, grade: str = "") -> str:
    """Synchronous OpenAI call for keyword definition with grade-appropriate language"""
    complexity_level = get_keyword_complexity_level(grade) if grade else "intermediate"
    
    if complexity_level == "simple":
        instruction = "Explain this in very simple words that a young child (ages 5-7) can understand."
    elif complexity_level == "intermediate":
        instruction = "Explain this clearly for elementary students (ages 7-11)."
    else:
        instruction = "Provide a precise academic definition suitable for secondary students (ages 11+)."
    
    prompt = f"{instruction}\n\nTerm: '{keyword}'"
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an educational content expert who provides clear, age-appropriate definitions."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=80
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("```json"):
            content = content[7:].strip("`").strip()
        elif content.startswith("```"):
            content = content.strip("`").strip()
        return content
    except Exception as e:
        logger.warning(f"Keyword definition generation failed for '{keyword}': {e}")
        return f"Definition of {keyword}"


async def get_keyword_definition(keyword: str, grade: str = "") -> str:
    """Get age-appropriate definition for a keyword using OpenAI"""
    return await run_in_threadpool(_get_keyword_definition_sync, keyword, grade)


def _get_keyword_pos_sync(keyword: str, context: str = "") -> str:
    """
    Synchronous helper to classify part of speech with improved accuracy
    """
    
    context_info = f" in the context of: {context}" if context else ""
    
    prompt = f"""Classify the part of speech for the word "{keyword}"{context_info}.

Consider how the word is typically used in educational content for elementary students.

Return ONLY one of these exact options:
- noun (person, place, thing, concept)
- verb (action word)
- adjective (descriptive word)
- adverb (modifies verbs/adjectives)
- preposition (shows relationship)
- conjunction (connecting word)

Word to classify: "{keyword}"

Part of speech:"""
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system", 
                    "content": "You are an expert linguist specializing in part of speech classification. Always provide accurate, single-word classifications."
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,  
            max_tokens=20  
        )
        
        content = response.choices[0].message.content.strip().lower()
        
        
        valid_pos = ["noun", "verb", "adjective", "adverb", "preposition", "conjunction", "pronoun"]
        
        
        for pos in valid_pos:
            if pos in content:
                return pos
        
        
        if "noun" in content or "thing" in content or "concept" in content:
            return "noun"
        elif "verb" in content or "action" in content:
            return "verb"
        elif "adjective" in content or "descriptive" in content:
            return "adjective"
        elif "adverb" in content:
            return "adverb"
        
        
        logger.warning(f"Could not determine POS for '{keyword}', response was: '{content}'")
        return "noun"
        
    except Exception as e:
        logger.warning(f"POS classification failed for '{keyword}': {e}")
        return "noun"


async def get_keyword_pos(keyword: str, context: str = "") -> str:
    """Get part of speech classification for a keyword"""
    return await run_in_threadpool(_get_keyword_pos_sync, keyword, context)


def _generate_keywords_sync(prompt: str) -> str:
    """Synchronous OpenAI call for keyword generation"""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a precise keyword generator for educational content. Generate exactly the requested number of relevant, unique keywords."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=200  
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Keyword generation failed: {e}")
        return ""


def extract_lesson_specific_content(lesson_content: Dict[str, Any], lesson_no: int) -> str:
    """
    Extract content specific to this lesson that can be used for keyword generation.
    This focuses on the unique aspects of each lesson.
    """
    content_parts = []
    
    
    if lesson_content.get("lesson_title"):
        content_parts.append(f"Title: {lesson_content['lesson_title']}")
    
   
    steps = lesson_content.get("steps", [])
    for i, step in enumerate(steps):
        step_info = f"Step {i+1}"
        if step.get("step_title"):
            step_info += f": {step['step_title']}"
        if step.get("step_description"):
            step_info += f" - {step['step_description']}"
        if step.get("skills"):
            skills = [skill.get("skill_name", "") for skill in step["skills"] if skill.get("skill_name")]
            if skills:
                step_info += f" (Skills: {', '.join(skills)})"
        content_parts.append(step_info)
    
  
    if lesson_content.get("metadata"):
        metadata = lesson_content["metadata"]
        if isinstance(metadata, dict):
            for key, value in metadata.items():
                if value and key not in ["lesson_id", "user_id", "generated_at"]:
                    content_parts.append(f"{key}: {value}")
    
    return "\n".join(content_parts)


async def generate_lesson_specific_keywords(
    lesson_content: Dict[str, Any],
    lesson_no: int,
    lesson_title: str,
    topic: str,
    subject: str,
    grade: str,
    used_keywords: Set[str],
    max_keywords: int = 10
) -> List[Dict[str, str]]:
    """
    Generate keywords specific to each lesson based on lesson content and number.
    Ensures keywords are unique across lessons in the same request.
    Now generates 8-12 keywords per lesson with grade-appropriate complexity.
    """
    try:
        # Determine complexity level based on grade
        complexity_level = get_keyword_complexity_level(grade)
        complexity_guidelines = get_complexity_guidelines(complexity_level)
        
        lesson_specific_content = extract_lesson_specific_content(lesson_content, lesson_no)
        
        exclusion_text = ""
        if used_keywords:
            exclusion_text = f"\nEXCLUDE these already used keywords: {', '.join(used_keywords)}"
        
        prompt = f"""
        Generate {max_keywords} unique, relevant keywords specifically for Lesson #{lesson_no}.
        Focus on terms that are particularly important for THIS specific lesson content.
        
        COMPLEXITY LEVEL: {complexity_level.upper()}
        {complexity_guidelines}
        
        Lesson Details:
        {lesson_specific_content}
        
        General Context:
        - Overall Topic: {topic}
        - Subject: {subject}
        - Grade: {grade}
        - This is lesson {lesson_no} in a series
        {exclusion_text}
        
        Requirements:
        1. Generate exactly {max_keywords} keywords
        2. Keywords MUST match the {complexity_level} complexity level (see guidelines above)
        3. Keywords must be relevant to the specific lesson content above
        4. Keywords must be appropriate for {grade} grade {subject}
        5. Keywords must be different from any previously used keywords
        6. Include a mix of:
           - Core concept terms (at appropriate complexity)
           - Action/skill words (grade-appropriate)
           - Descriptive terms (suitable for age group)
           - Subject-specific vocabulary (matching complexity level)
        7. Return only the keywords as a comma-separated list
        
        Return format: keyword1, keyword2, keyword3, keyword4, keyword5, keyword6, keyword7, keyword8, keyword9, keyword10, keyword11, keyword12
        """
        
        response = await run_in_threadpool(_generate_keywords_sync, prompt)
        
        keywords_text = response.strip()
        if not keywords_text:
            logger.warning(f"Empty keywords response for lesson {lesson_no}")
            return []
            
        keyword_words = [kw.strip() for kw in keywords_text.split(",") if kw.strip()]
        
        keywords_list = []
        attempts = 0
        max_attempts = max_keywords * 2 
        
        for word in keyword_words:
            if attempts >= max_attempts:
                break
                
            word = word.strip()
            if word and word.lower() not in used_keywords and len(keywords_list) < max_keywords:
                definition = await get_keyword_definition(word, grade)
                pos = await get_keyword_pos(word)
                keywords_list.append({
                    "word": word,
                    "definition": definition,
                    "part_of_speech": pos
                })
            else:
                logger.info(f"Skipping duplicate or invalid keyword: {word}")
            
            attempts += 1
        
       
        if len(keywords_list) < 8: 
            additional_keywords = await generate_additional_keywords(
                topic=topic,
                subject=subject,
                grade=grade,
                existing_keywords=used_keywords.union({kw["word"].lower() for kw in keywords_list}),
                needed_count=8 - len(keywords_list),
                complexity_level=complexity_level
            )
            keywords_list.extend(additional_keywords)
        
        logger.info(f"Generated {len(keywords_list)} unique {complexity_level}-level keywords for lesson {lesson_no}")
        return keywords_list
        
    except Exception as e:
        logger.warning(f"Lesson-specific keyword generation failed for lesson {lesson_no}: {e}")
       
        return await generate_fallback_keywords(topic, subject, grade, max_keywords)


async def generate_additional_keywords(
    topic: str,
    subject: str,
    grade: str,
    existing_keywords: Set[str],
    needed_count: int,
    complexity_level: str = None
) -> List[Dict[str, str]]:
    """Generate additional keywords when the initial generation doesn't produce enough"""
    
    if complexity_level is None:
        complexity_level = get_keyword_complexity_level(grade)
    
    complexity_guidelines = get_complexity_guidelines(complexity_level)
    exclusion_text = f"\nEXCLUDE these keywords: {', '.join(existing_keywords)}"
    
    prompt = f"""
    Generate {needed_count} additional educational keywords for:
    - Topic: {topic}
    - Subject: {subject}
    - Grade: {grade}
    
    COMPLEXITY LEVEL: {complexity_level.upper()}
    {complexity_guidelines}
    {exclusion_text}
    
    Focus on:
    - Basic vocabulary terms (at {complexity_level} level)
    - Learning action words (grade-appropriate)
    - General subject concepts (matching complexity)
    - Age-appropriate terminology
    
    Return only keywords as a comma-separated list.
    """
    
    try:
        response = await run_in_threadpool(_generate_keywords_sync, prompt)
        keyword_words = [kw.strip() for kw in response.strip().split(",") if kw.strip()]
        
        additional_keywords = []
        for word in keyword_words:
            if word.lower() not in existing_keywords and len(additional_keywords) < needed_count:
                definition = await get_keyword_definition(word, grade)
                pos = await get_keyword_pos(word)
                additional_keywords.append({
                    "word": word,
                    "definition": definition,
                    "part_of_speech": pos
                })
        
        return additional_keywords
        
    except Exception as e:
        logger.warning(f"Additional keyword generation failed: {e}")
        return []


async def generate_fallback_keywords(
    topic: str,
    subject: str,
    grade: str,
    count: int
) -> List[Dict[str, str]]:
    """Generate basic fallback keywords when all else fails, with grade-appropriate complexity"""
    
    complexity_level = get_keyword_complexity_level(grade)
    
    # Different fallback keywords based on complexity level
    fallback_sets = {
        "simple": [
            "learn", "play", "look", "find", "make", "draw", 
            "count", "read", "write", "think", "share", "help"
        ],
        "intermediate": [
            "learning", "education", "knowledge", "understanding", "practice",
            "skill", "concept", "activity", "lesson", "study", "explore", "discover"
        ],
        "advanced": [
            "analyze", "evaluate", "synthesize", "methodology", "terminology",
            "comprehension", "application", "investigation", "hypothesis", "criteria"
        ]
    }
    
    fallback_keywords = fallback_sets.get(complexity_level, fallback_sets["intermediate"])
    
    keywords_list = []
    for i, word in enumerate(fallback_keywords[:count]):
        definition = await get_keyword_definition(word, grade)
        pos = await get_keyword_pos(word)
        keywords_list.append({
            "word": word,
            "definition": definition,
            "part_of_speech": pos
        })
    
    logger.info(f"Generated {len(keywords_list)} fallback keywords at {complexity_level} level")
    return keywords_list