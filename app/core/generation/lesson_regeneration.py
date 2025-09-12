from typing import Optional, Dict, Any, List
import uuid
from datetime import datetime
import json
import os
from fastapi.concurrency import run_in_threadpool
from openai import OpenAI

from app.models.lesson import Lesson
from app.config import settings
from app.utils.logging import get_logger
from app.services.storage_service import storage_service
from app.core.generation.first_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.core.generation.get_resources_url import get_pd_resource_url, get_pd_resource_url_with_learning_objective
from app.core.generation.thinking_lens_generator import generate_thinking_lens
from app.core.generation.key_learning import generate_badge_objectives

logger = get_logger(__name__)
client = OpenAI(api_key=settings.openai_api_key)
image_desc_path = r"scripts/image_descriptions.json"
pdf_desc_path = r"scripts/pdf_descriptions_short.json"

with open(image_desc_path, "r", encoding="utf-8") as f:
    image_descriptions = json.load(f)
with open(pdf_desc_path, "r", encoding="utf-8") as f:
    pdf_descriptions = json.load(f)

image_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                   for item in image_descriptions}
pdf_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                 for item in pdf_descriptions}


def get_lesson_attr(lesson, attr_name, default=None):
    """Helper to get lesson attributes from both objects and dicts"""
    if hasattr(lesson, attr_name):
        return getattr(lesson, attr_name, default)
    elif isinstance(lesson, dict):
        return lesson.get(attr_name, default)
    return default


def _get_keyword_definition_sync(keyword: str) -> str:
    """Synchronous OpenAI call for keyword definition"""
    prompt = f"Provide a concise and clear definition for the term: '{keyword}'."
    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": "You are a lesson generator for manual flow."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=60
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


async def get_keyword_definition(keyword: str) -> str:
    return await run_in_threadpool(_get_keyword_definition_sync, keyword)


def _get_keyword_pos_sync(keyword: str) -> str:
    """Synchronous helper to classify part of speech (noun, verb, adjective, etc.)"""
    prompt = f"Identify the main part of speech of the word: '{keyword}'. Answer with only one word like 'noun', 'verb', 'adjective', etc."
    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": "You are a precise linguistic classifier."},
                {"role": "user", "content": prompt}
            ],
            temperature=0,
            max_tokens=10
        )
        content = response.choices[0].message.content.strip().lower()
        return content
    except Exception as e:
        logger.warning(f"POS classification failed for '{keyword}': {e}")
        return "unknown"


async def get_keyword_pos(keyword: str) -> str:
    return await run_in_threadpool(_get_keyword_pos_sync, keyword)


async def get_lesson_with_steps(lesson_id: str) -> Optional[Any]:
    """
    Fetch lesson with steps using multiple strategies.
    
    Args:
        lesson_id: ID of the lesson to fetch
        
    Returns:
        Lesson object/dict with steps or None if not found
    """
    existing_lesson = None
    try:
        existing_lesson = await storage_service.get_lesson_by_id(lesson_id)
    except:
        pass
    
    if not existing_lesson:
        try:
            existing_lesson = await storage_service.get_lesson(lesson_id)
        except:
            pass
    
    return existing_lesson


async def get_steps_data(existing_lesson: Any, lesson_id: str) -> List[Dict[str, Any]]:
    """
    Extract steps data from lesson using multiple strategies.
    
    Args:
        existing_lesson: The lesson object/dict
        lesson_id: ID of the lesson for database fallback
        
    Returns:
        List of steps data
    """
    steps_data = []
    if hasattr(existing_lesson, 'steps') and existing_lesson.steps:
        steps_data = existing_lesson.steps
        logger.info(f"Got steps from object attribute: {len(steps_data)}")
    elif isinstance(existing_lesson, dict):
        if existing_lesson.get('steps'):
            steps_data = existing_lesson.get('steps')
            logger.info(f"Got steps from dict: {len(steps_data)}")
        else:
            logger.info(f"Dict keys available: {list(existing_lesson.keys())}")
    
    
    if not steps_data:
        logger.warning(f"No steps found in lesson object, trying direct database query")
        try:
            from app.database.supabase_client import supabase_client
            steps_response = supabase_client.client.table("steps").select(
                "*, skills(*), skill_metadata(*)"
            ).eq("lesson_id", lesson_id).order("step_order").execute()
            
            if steps_response.data:
                steps_data = steps_response.data
                logger.info(f"Got {len(steps_data)} steps from direct database query")
            else:
                logger.error("No steps found in database either")
                
        except Exception as e:
            logger.error(f"Failed to get steps from database: {str(e)}")
    
    return steps_data


def extract_lesson_parameters(existing_lesson: Any, steps_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extract original lesson parameters from existing lesson and steps data.
    
    Args:
        existing_lesson: The original lesson object/dict
        steps_data: List of step data
        
    Returns:
        Dictionary containing lesson parameters for regeneration
    """
    original_step_count = len(steps_data) if steps_data else 0
    logger.info(f"Original lesson has {original_step_count} steps")
    try:
        total_difficulty = 0
        preferred_blocks = []
        
        for step in steps_data:
            
            if hasattr(step, 'difficulty'):
                total_difficulty += step.difficulty
                preferred_blocks.append(step.type)
            elif isinstance(step, dict):
                total_difficulty += step.get('difficulty', 0.5)
                preferred_blocks.append(step.get('type', 'SayIt'))
            else:
              
                total_difficulty += 0.5
                preferred_blocks.append('SayIt')
                
        average_difficulty = total_difficulty / original_step_count if original_step_count > 0 else 0.5
        preferred_blocks = list(set(preferred_blocks)) if preferred_blocks else ["SayIt", "MapIt", "BuildIt"]
        
    except Exception as e:
        logger.warning(f"Error calculating difficulty, using defaults: {str(e)}")
        average_difficulty = 0.5
        preferred_blocks = ["SayIt", "MapIt", "BuildIt"]
    
    
    return {
        "topic": get_lesson_attr(existing_lesson, 'topic', 'Unknown Topic'),
        "subject": get_lesson_attr(existing_lesson, 'subject', 'General'),
        "grade": get_lesson_attr(existing_lesson, 'grade', 'Grade 5'),
        "curriculum": get_lesson_attr(existing_lesson, 'curriculum', 'General'),
        "available_time_minutes": get_lesson_attr(existing_lesson, 'available_time_minutes', 60),
        "program": get_lesson_attr(existing_lesson, 'program', 'General'),
        "learning_objective": get_lesson_attr(existing_lesson, 'learning_objective', ''),
        "lesson_generation_count": get_lesson_attr(existing_lesson, 'lesson_generation_count', 0),
        "step_count": original_step_count,
        "difficulty": average_difficulty,
        "preferred_blocks": preferred_blocks
    }


async def regenerate_lesson_with_same_params(
    topic: str,
    subject: str,
    grade: str,
    curriculum: str,
    step_count: int,
    difficulty: float,
    available_time_minutes: int,
    preferred_blocks: List[str],
    program: str,
    learning_objective: str = "",
    existing_lesson = None
) -> Dict[str, Any]:
    """
    Generate a new lesson using the same parameters as the original.
    This reuses the existing lesson generation pipeline.
    
    Args:
        topic: Lesson topic
        subject: Subject area
        grade: Grade level
        curriculum: Curriculum type
        step_count: Number of steps in lesson
        difficulty: Difficulty level (0-1)
        available_time_minutes: Time available for lesson
        preferred_blocks: List of preferred block types
        program: Program type
        learning_objective: Learning objective
        existing_lesson: Original lesson for reference
        
    Returns:
        Dictionary containing the new lesson data
    """
    try:
        
        initial_lesson = generate_initial_lesson(
            topic=topic,
            subject=subject,
            grade=grade,
            difficulty=difficulty,
            step_count=step_count,
            available_time_minutes=available_time_minutes,
            curriculum=curriculum,
            preferred_blocks=preferred_blocks,
            program=program,
            learning_objective=learning_objective
        )
        
        
        skill_color_list = [
            {
                "step": step["step"],
                "skill": step["skill"],
                "color": step["color"]
            }
            for step in initial_lesson["steps"]
        ]
        
        
        enriched_data = enrich_steps(skill_color_list)
        
        
        enhanced_lesson = enhance_lesson_with_teacher_instructions(
            initial_lesson, 
            enriched_data
        )
        
        
        if existing_lesson:
            original_title = get_lesson_attr(existing_lesson, 'lesson_title', f'Lesson on {topic}')
            enhanced_lesson["lesson_title"] = original_title
            logger.info(f"Keeping original lesson title: {original_title}")
        
        return enhanced_lesson
        
    except Exception as e:
        logger.error(f"Error in lesson generation pipeline: {str(e)}")
        raise


async def prepare_pd_resources(learning_objective: str, topic: str, subject: str) -> Dict[str, Any]:
    """
    Fetch and prepare PD resources for the lesson.
    
    Args:
        learning_objective: Learning objective if available
        topic: Lesson topic
        subject: Subject area
        
    Returns:
        Dictionary containing PD resources data
    """
    all_pd_resources_img_with_scores = []
    all_pd_resources_pdfs_with_scores = []
    
    try:
        if learning_objective:
            resource_data = get_pd_resource_url_with_learning_objective(learning_objective)
            all_pd_resources_img_with_scores.extend(resource_data.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(resource_data.get("pd_resources_pdfs_with_scores", []))
        else:
            resource_data = get_pd_resource_url(topic, subject)
            all_pd_resources_img_with_scores.extend(resource_data.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(resource_data.get("pd_resources_pdfs_with_scores", []))
            
    except Exception as e:
        logger.warning(f"Failed to fetch PD resources for regenerated lesson: {str(e)}")
    
    
    pdf_resource = all_pd_resources_pdfs_with_scores[0] if all_pd_resources_pdfs_with_scores else {}
    img_resource = all_pd_resources_img_with_scores[0] if all_pd_resources_img_with_scores else {}
    
    return {
        "pd_resource_pdf_url": pdf_resource.get("url"),
        "pd_resource_pdf_score": pdf_resource.get("score"),
        "pd_resource_pdf_file_name": os.path.basename(pdf_resource["url"]) if pdf_resource.get("url") else None,
        "pd_resource_pdf_description": pdf_desc_dict.get(os.path.basename(pdf_resource["url"]), "") if pdf_resource.get("url") else None,
        "pd_resource_img_url": img_resource.get("url"),
        "pd_resource_img_score": img_resource.get("score"),
        "pd_resource_img_file_name": os.path.basename(img_resource["url"]) if img_resource.get("url") else None,
        "pd_resource_img_description": image_desc_dict.get(os.path.basename(img_resource["url"]), "") if img_resource.get("url") else None
    }


async def process_keywords(keywords_data: List) -> List[Dict[str, str]]:
    """
    Process keywords with definitions and part of speech.
    
    Args:
        keywords_data: Raw keywords data from lesson
        
    Returns:
        List of processed keywords with definitions and POS
    """
    keywords_list = []
    for kw in keywords_data:
        word = kw.get("word") if isinstance(kw, dict) else kw
        definition = kw.get("definition") if isinstance(kw, dict) and kw.get("definition") else ""
        if not definition:
            definition = await get_keyword_definition(word)
        pos = await get_keyword_pos(word)
        keywords_list.append({
            "word": word,
            "definition": definition,
            "part_of_speech": pos
        })
    return keywords_list


async def replace_lesson_steps(lesson_id: str, new_lesson_data: Dict[str, Any]):
    """
    Replace all steps for a lesson with new ones.
    This involves deleting old steps and creating new ones.
    
    Args:
        lesson_id: ID of the lesson to update steps for
        new_lesson_data: New lesson data containing steps
    """
    try:
        from app.database.supabase_client import supabase_client
        
      
        supabase_client.client.table("skill_metadata").delete().eq("lesson_id", lesson_id).execute()
        supabase_client.client.table("skills").delete().eq("lesson_id", lesson_id).execute()
        supabase_client.client.table("steps").delete().eq("lesson_id", lesson_id).execute()
        
        
        lesson_plan = new_lesson_data.get("lesson_plan", []) if isinstance(new_lesson_data, dict) else new_lesson_data
        
        for i, step_data in enumerate(lesson_plan):
            step_definition_value = step_data.get("step_definition", "")
            if not step_definition_value and "step_definitions" in step_data:
                
                definitions = step_data.get("step_definitions", [])
                if isinstance(definitions, list) and definitions:
                    step_definition_value = definitions[0] if len(definitions) == 1 else " ".join(definitions)
                elif isinstance(definitions, str):
                    step_definition_value = definitions
            
            
            step_id = str(uuid.uuid4())
            
            step_insert_data = {
                "step_id": step_id,
                "lesson_id": lesson_id,
                "title": step_data.get("title", step_data.get("step", "")),
                "difficulty": step_data.get("difficulty", 0.5),
                "description": step_data.get("description", step_definition_value),
                "step_definition": step_definition_value,
                "type": step_data.get("type", step_data.get("block", "SayIt")),
                "complexity_level": step_data.get("complexity_level", step_data.get("color_level", "Getting Started")),
                "complexity_level_description": step_data.get("complexity_level_description", ""),
                "teacher_instructions": step_data.get("teacher_instructions", []),
                "time_allocated_minutes": step_data.get("time_allocated_minutes", step_data.get("time_allocated", 10)),
                "time_rationale": step_data.get("time_rationale", ""),
                "step_order": i + 1
            }
            
            try:
                step_response = supabase_client.client.table("steps").insert(step_insert_data).execute()
                logger.info(f"Successfully inserted step {step_id} for lesson {lesson_id}")
            except Exception as step_error:
                logger.error(f"Failed to insert step {step_id}: {str(step_error)}")
                raise
            
            
            skills_list = step_data.get("skills", [])
            
            
            if not skills_list and step_data.get("skill"):
                skills_list = [{
                    "name": step_data.get("skill"),
                    "color": step_data.get("color", "Green"),
                    "icon_url": "",
                    "category": ""
                }]
            
            for skill_data in skills_list:
                skill_id = str(uuid.uuid4())
                skill_insert_data = {
                    "skill_id": skill_id,
                    "lesson_id": lesson_id,
                    "step_id": step_id,
                    "name": skill_data.get("name", skill_data.get("skill", "")),
                    "color": skill_data.get("color", "Green"),
                    "icon_url": skill_data.get("icon_url", ""),
                    "category": skill_data.get("category", "")
                }
                try:
                    supabase_client.client.table("skills").insert(skill_insert_data).execute()
                    logger.info(f"Successfully inserted skill {skill_id} for step {step_id}")
                except Exception as skill_error:
                    logger.error(f"Failed to insert skill {skill_id}: {str(skill_error)}")
                    raise
            
            
            metadata_list = step_data.get("skill_metadata", [])
            for meta_data in metadata_list:
                metadata_id = str(uuid.uuid4())
                meta_insert_data = {
                    "metadata_id": metadata_id,
                    "lesson_id": lesson_id,
                    "step_id": step_id,
                    "supporting_question": meta_data.get("supporting_question", ""),
                    "media": meta_data.get("media", [])
                }
                try:
                    supabase_client.client.table("skill_metadata").insert(meta_insert_data).execute()
                    logger.info(f"Successfully inserted metadata {metadata_id} for step {step_id}")
                except Exception as metadata_error:
                    logger.error(f"Failed to insert metadata {metadata_id}: {str(metadata_error)}")
                    raise
        
        step_count = len(lesson_plan) if lesson_plan else len(new_lesson_data)
        logger.info(f"Successfully replaced {step_count} steps for lesson {lesson_id}")
        
    except Exception as e:
        logger.error(f"Error replacing lesson steps: {str(e)}")
        raise


def calculate_lesson_parameters(existing_lesson: Any, steps_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate current parameters from lesson and steps for regeneration info.
    
    Args:
        existing_lesson: The lesson object/dict
        steps_data: List of step data
        
    Returns:
        Dictionary containing calculated parameters
    """
    step_count = len(steps_data) if steps_data else 0
    
    
    try:
        if step_count > 0:
            if hasattr(steps_data[0], 'difficulty'):
                
                total_difficulty = sum(step.difficulty for step in steps_data)
                preferred_blocks = list(set(step.type for step in steps_data))
            else:
                
                total_difficulty = sum(step.get('difficulty', 0.5) for step in steps_data)
                preferred_blocks = list(set(step.get('type', 'SayIt') for step in steps_data))
            average_difficulty = total_difficulty / step_count
        else:
            average_difficulty = 0.5
            preferred_blocks = ["SayIt", "MapIt", "BuildIt"]
    except Exception as e:
        logger.warning(f"Error calculating parameters: {str(e)}")
        average_difficulty = 0.5
        preferred_blocks = ["SayIt", "MapIt", "BuildIt"]
    
    return {
        "topic": get_lesson_attr(existing_lesson, 'topic'),
        "subject": get_lesson_attr(existing_lesson, 'subject'),
        "grade": get_lesson_attr(existing_lesson, 'grade'),
        "curriculum": get_lesson_attr(existing_lesson, 'curriculum'),
        "step_count": step_count,
        "average_difficulty": average_difficulty,
        "available_time_minutes": get_lesson_attr(existing_lesson, 'available_time_minutes', 60),
        "preferred_blocks": preferred_blocks,
        "program": get_lesson_attr(existing_lesson, 'program'),
        "learning_objective": get_lesson_attr(existing_lesson, 'learning_objective')
    }


def format_current_steps(steps_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Format steps data for regeneration info response.
    
    Args:
        steps_data: Raw steps data
        
    Returns:
        Formatted steps data
    """
    return [
        {
            "title": step.title if hasattr(step, 'title') else step.get('title', ''),
            "type": step.type if hasattr(step, 'type') else step.get('type', ''),
            "difficulty": step.difficulty if hasattr(step, 'difficulty') else step.get('difficulty', 0.5),
            "time_allocated": step.time_allocated_minutes if hasattr(step, 'time_allocated_minutes') else step.get('time_allocated_minutes', 0)
        }
        for step in steps_data
    ] if steps_data else []