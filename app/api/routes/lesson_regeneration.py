# app/api/routes/lesson_regeneration.py

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional, Dict, Any, List
import uuid
from datetime import datetime
import json
import os
from fastapi.concurrency import run_in_threadpool
from openai import OpenAI

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.services.storage_service import storage_service
from app.core.generation.First_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.core.generation.lesson_generator import generate_unique_lesson_title
from app.core.generation.get_resources_url import get_pd_resource_url, get_pd_resource_url_with_learning_objective
from app.models.lesson import Lesson
from app.config import settings
from app.core.generation.thinking_lens_generator import generate_thinking_lens
from app.core.generation.key_learning import generate_badge_objectives
router = APIRouter(prefix="/lessons", tags=["lesson-regeneration"])
logger = get_logger(__name__)
client = OpenAI(api_key=settings.openai_api_key)

# Load image and PDF descriptions (same as lesson.py)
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


def get_lesson_attr(lesson, attr_name, default=None):
    """Helper to get lesson attributes from both objects and dicts"""
    if hasattr(lesson, attr_name):
        return getattr(lesson, attr_name, default)
    elif isinstance(lesson, dict):
        return lesson.get(attr_name, default)
    return default


@router.post("/{lesson_id}/regenerate", response_model=LessonResponse)
async def regenerate_lesson(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Regenerate an existing lesson with the same parameters but new content.
    
    This endpoint:
    1. Fetches the existing lesson by ID
    2. Extracts the original lesson parameters (topic, grade, step count, etc.)
    3. Uses the existing generation logic to create a completely new lesson
    4. Maintains the same number of steps as the original
    5. Updates the lesson data in the database
    
    Args:
        lesson_id: ID of the lesson to regenerate
        current_user: Current user ID (from auth)
        
    Returns:
        Newly generated lesson with the same parameters as the original
    """
    try:
        # Step 1: Fetch the existing lesson with full details
        logger.info(f"Starting lesson regeneration for lesson_id: {lesson_id}")
        
        # Try both methods to get the lesson with steps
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
        
        if not existing_lesson:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found"
            )
        
        # Log the structure to understand what we're working with
        logger.info(f"Lesson data structure: user_id={get_lesson_attr(existing_lesson, 'user_id', 'unknown')}")
        logger.info(f"Lesson has steps attribute: {hasattr(existing_lesson, 'steps')}")
        if isinstance(existing_lesson, dict):
            logger.info(f"Lesson dict keys: {list(existing_lesson.keys())}")
            logger.info(f"Steps in dict: {len(existing_lesson.get('steps', []))}")
        elif hasattr(existing_lesson, 'steps'):
            logger.info(f"Steps in object: {len(existing_lesson.steps) if existing_lesson.steps else 0}")
        
        # Step 2: Check user ownership - handle both object and dict access
        lesson_user_id = get_lesson_attr(existing_lesson, 'user_id')
        if str(lesson_user_id) != str(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to regenerate this lesson"
            )
        
        # Step 3: Extract original lesson parameters with comprehensive fallbacks
        steps_data = []
        
        # Try multiple approaches to get steps data
        if hasattr(existing_lesson, 'steps') and existing_lesson.steps:
            steps_data = existing_lesson.steps
            logger.info(f"Got steps from object attribute: {len(steps_data)}")
        elif isinstance(existing_lesson, dict):
            if existing_lesson.get('steps'):
                steps_data = existing_lesson.get('steps')
                logger.info(f"Got steps from dict: {len(steps_data)}")
            else:
                logger.info(f"Dict keys available: {list(existing_lesson.keys())}")
        
        # If still no steps, try direct database query
        if not steps_data:
            logger.warning(f"No steps found in lesson object, trying direct database query")
            try:
                from app.database.supabase_client import supabase_client
                
                # Query steps directly from database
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
        
        original_step_count = len(steps_data) if steps_data else 0
        logger.info(f"Original lesson has {original_step_count} steps")
        
        if original_step_count == 0:
            logger.error("No steps found in original lesson - cannot regenerate")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Original lesson has no steps to regenerate from. The lesson may be corrupted or incomplete."
            )
        
        # Calculate average difficulty from existing steps with robust handling
        try:
            total_difficulty = 0
            preferred_blocks = []
            
            for step in steps_data:
                # Handle different step data structures
                if hasattr(step, 'difficulty'):
                    total_difficulty += step.difficulty
                    preferred_blocks.append(step.type)
                elif isinstance(step, dict):
                    total_difficulty += step.get('difficulty', 0.5)
                    preferred_blocks.append(step.get('type', 'SayIt'))
                else:
                    # Fallback for unknown structure
                    total_difficulty += 0.5
                    preferred_blocks.append('SayIt')
                    
            average_difficulty = total_difficulty / original_step_count if original_step_count > 0 else 0.5
            preferred_blocks = list(set(preferred_blocks)) if preferred_blocks else ["SayIt", "MapIt", "BuildIt"]
            
        except Exception as e:
            logger.warning(f"Error calculating difficulty, using defaults: {str(e)}")
            average_difficulty = 0.5
            preferred_blocks = ["SayIt", "MapIt", "BuildIt"]
        
        # Extract lesson properties with robust handling
        topic = get_lesson_attr(existing_lesson, 'topic', 'Unknown Topic')
        subject = get_lesson_attr(existing_lesson, 'subject', 'General')
        grade = get_lesson_attr(existing_lesson, 'grade', 'Grade 5')
        curriculum = get_lesson_attr(existing_lesson, 'curriculum', 'General')
        available_time_minutes = get_lesson_attr(existing_lesson, 'available_time_minutes', 60)
        program = get_lesson_attr(existing_lesson, 'program', 'General')
        learning_objective = get_lesson_attr(existing_lesson, 'learning_objective', '')
        lesson_generation_count = get_lesson_attr(existing_lesson, 'lesson_generation_count', 0)
        
        logger.info(f"Regenerating lesson with parameters: topic={topic}, "
                   f"grade={grade}, step_count={original_step_count}, "
                   f"difficulty={average_difficulty}, blocks={preferred_blocks}")
        
        # Step 4: Generate new lesson using existing logic
        new_lesson_data = await _regenerate_lesson_with_same_params(
            topic=topic,
            subject=subject,
            grade=grade,
            curriculum=curriculum,
            step_count=original_step_count,
            difficulty=average_difficulty,
            available_time_minutes=available_time_minutes,
            preferred_blocks=preferred_blocks,
            program=program,
            learning_objective=learning_objective,
            existing_lesson=existing_lesson
        )
        
        # Step 5: Increment generation count
        new_generation_count = lesson_generation_count + 1
        
        # Step 6: Update the lesson in database
        updated_lesson_data = await _update_lesson_with_new_data(
            lesson_id=lesson_id,
            user_id=current_user,
            new_lesson_data=new_lesson_data,
            generation_count=new_generation_count,
            original_lesson=existing_lesson,
            current_user=current_user
        )
        
        logger.info(f"Successfully regenerated lesson {lesson_id} (generation #{new_generation_count})")
        
        return updated_lesson_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error regenerating lesson {lesson_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to regenerate lesson: {str(e)}"
        )


async def _regenerate_lesson_with_same_params(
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
    """
    try:
        # Step 1: Generate initial lesson structure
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
        
        # Step 2: Prepare skill color list for enrichment
        skill_color_list = [
            {
                "step": step["step"],
                "skill": step["skill"],
                "color": step["color"]
            }
            for step in initial_lesson["steps"]
        ]
        
        # Step 3: Enrich steps with additional metadata
        enriched_data = enrich_steps(skill_color_list)
        
        # Step 4: Enhance lesson with teacher instructions using LLM
        enhanced_lesson = enhance_lesson_with_teacher_instructions(
            initial_lesson, 
            enriched_data
        )
        
        # Step 5: Keep the original lesson title - don't regenerate it
        # Regeneration should only change the content, not the title
        if existing_lesson:
            original_title = get_lesson_attr(existing_lesson, 'lesson_title', f'Lesson on {topic}')
            enhanced_lesson["lesson_title"] = original_title
            logger.info(f"Keeping original lesson title: {original_title}")
        
        return enhanced_lesson
        
    except Exception as e:
        logger.error(f"Error in lesson generation pipeline: {str(e)}")
        raise


async def _update_lesson_with_new_data(
    lesson_id: str,
    user_id: str,
    new_lesson_data: Dict[str, Any],
    generation_count: int,
    original_lesson: Lesson,
    current_user: str
) -> LessonResponse:
    """
    Update the existing lesson with new generated data while preserving metadata.
    """
    try:
        # Transform the new lesson data to the expected format
        request_meta = {
            "topic": get_lesson_attr(original_lesson, 'topic'),
            "grade": get_lesson_attr(original_lesson, 'grade'),
            "subject": get_lesson_attr(original_lesson, 'subject'),
            "curriculum": get_lesson_attr(original_lesson, 'curriculum'),
            "program": get_lesson_attr(original_lesson, 'program'),
            "learning_objective": get_lesson_attr(original_lesson, 'learning_objective'),
            "lesson_no": get_lesson_attr(original_lesson, 'lesson_no', 1)
        }
        
        # Handle difficulty calculation safely
        try:
            if hasattr(original_lesson, 'steps') and original_lesson.steps:
                steps_data = original_lesson.steps
                if hasattr(steps_data[0], 'difficulty'):
                    # Object-style access
                    total_difficulty = sum(step.difficulty for step in steps_data)
                else:
                    # Dict-style access
                    total_difficulty = sum(step.get('difficulty', 0.5) for step in steps_data)
                request_meta["difficulty"] = total_difficulty / len(steps_data) if len(steps_data) > 0 else 0.5
            else:
                request_meta["difficulty"] = 0.5
        except Exception as e:
            logger.warning(f"Error calculating difficulty for request_meta: {str(e)}")
            request_meta["difficulty"] = 0.5
        
        # The lesson_title should stay the same - don't regenerate it
        original_title = get_lesson_attr(original_lesson, 'lesson_title', f'Lesson on {request_meta["topic"]}')
        if "lesson_title" not in new_lesson_data:
            new_lesson_data["lesson_title"] = original_title
        else:
            # Override any generated title with the original
            new_lesson_data["lesson_title"] = original_title
        
        transformed_lesson = transform_llm_output_to_lesson_response(
            new_lesson_data, 
            request_meta
        )
        
        # Fetch PD resources with scores (similar to lesson.py)
        all_pd_resources_img_with_scores = []
        all_pd_resources_pdfs_with_scores = []
        
        try:
            learning_obj = get_lesson_attr(original_lesson, 'learning_objective')
            topic = get_lesson_attr(original_lesson, 'topic')
            subject = get_lesson_attr(original_lesson, 'subject')
            
            if learning_obj:
                resource_data = get_pd_resource_url_with_learning_objective(learning_obj)
                all_pd_resources_img_with_scores.extend(resource_data.get("pd_resources_with_scores", []))
                all_pd_resources_pdfs_with_scores.extend(resource_data.get("pd_resources_pdfs_with_scores", []))
            else:
                resource_data = get_pd_resource_url(topic, subject)
                all_pd_resources_img_with_scores.extend(resource_data.get("pd_resources_with_scores", []))
                all_pd_resources_pdfs_with_scores.extend(resource_data.get("pd_resources_pdfs_with_scores", []))
                
        except Exception as e:
            logger.warning(f"Failed to fetch PD resources for regenerated lesson: {str(e)}")
        
        # Process keywords with definitions and part of speech (similar to lesson.py)
        keywords_list = []
        for kw in transformed_lesson.get("keywords", []):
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
        
        # Create PD resources object (similar to lesson.py format)
        pdf_resource = all_pd_resources_pdfs_with_scores[0] if all_pd_resources_pdfs_with_scores else {}
        img_resource = all_pd_resources_img_with_scores[0] if all_pd_resources_img_with_scores else {}
        
        pd_resources_obj = {
            "pd_resource_pdf_url": pdf_resource.get("url"),
            "pd_resource_pdf_score": pdf_resource.get("score"),
            "pd_resource_pdf_file_name": os.path.basename(pdf_resource["url"]) if pdf_resource.get("url") else None,
            "pd_resource_pdf_description": pdf_desc_dict.get(os.path.basename(pdf_resource["url"]), "") if pdf_resource.get("url") else None,
            "pd_resource_img_url": img_resource.get("url"),
            "pd_resource_img_score": img_resource.get("score"),
            "pd_resource_img_file_name": os.path.basename(img_resource["url"]) if img_resource.get("url") else None,
            "pd_resource_img_description": image_desc_dict.get(os.path.basename(img_resource["url"]), "") if img_resource.get("url") else None
        }
        
        # Prepare update data - exclude lesson_title to avoid unique constraint violation
        update_data = {
            "lesson_generation_count": generation_count,
            "pd_resources": pd_resources_obj,
            "keywords": keywords_list,
            "updated_at": datetime.utcnow().isoformat()
            # Deliberately NOT updating lesson_title to avoid unique constraint violation
        }
        
        # Update lesson in database
        success = await storage_service.update_lesson(lesson_id, str(current_user), update_data)
        
        if not success:
            raise Exception("Failed to update lesson in database")
        
        # Delete old steps and create new ones
        await _replace_lesson_steps(lesson_id, new_lesson_data)
        
        # Return the updated lesson response with original title preserved
        original_title = get_lesson_attr(original_lesson, 'lesson_title', f'Lesson on {request_meta["topic"]}')
        thinking_lens = generate_thinking_lens(
               lesson_title=original_title,
               topic=topic,
               subject=request_meta["subject"],
               grade=request_meta["grade"],  )
        badge_objectives = generate_badge_objectives(
             topic=request_meta["topic"],
             subject=request_meta["subject"],
             grade=request_meta["grade"]
)
        response = LessonResponse(
            lesson_id=lesson_id,
            user_id=str(get_lesson_attr(original_lesson, 'user_id')),
            organization_id=get_lesson_attr(original_lesson, 'organization_id'),
            available_time_minutes=get_lesson_attr(original_lesson, 'available_time_minutes', 60),
            lesson_generation_count=generation_count,
            topic=request_meta["topic"],
            subject=request_meta["subject"],
            grade=request_meta["grade"],
            curriculum=request_meta["curriculum"],
            difficulty=request_meta["difficulty"],
            blocks=transformed_lesson["blocks"],
            metadata=transformed_lesson["metadata"],
            program=request_meta["program"],
            learning_objective=request_meta["learning_objective"],
            lesson_title=original_title, 
            lesson_no=request_meta["lesson_no"],
            pd_resources=pd_resources_obj,
            steps=transformed_lesson.get("steps", []),
            keywords=keywords_list,
            generated_at=datetime.utcnow().isoformat(),
            scaffolds=transformed_lesson.get("scaffolds", []),
            scaffold_resources=transformed_lesson.get("scaffold_resources", []),
            badge_objectives=badge_objectives,
            thinking_lens=thinking_lens
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error updating lesson data: {str(e)}")
        raise


async def _replace_lesson_steps(lesson_id: str, new_lesson_data: Dict[str, Any]):
    """
    Replace all steps for a lesson with new ones.
    This involves deleting old steps and creating new ones.
    """
    try:
        from app.database.supabase_client import supabase_client
        
        # Delete old steps, skills, and skill_metadata in correct order
        supabase_client.client.table("skill_metadata").delete().eq("lesson_id", lesson_id).execute()
        supabase_client.client.table("skills").delete().eq("lesson_id", lesson_id).execute()
        supabase_client.client.table("steps").delete().eq("lesson_id", lesson_id).execute()
        
        # Create new steps from the lesson plan
        lesson_plan = new_lesson_data.get("lesson_plan", []) if isinstance(new_lesson_data, dict) else new_lesson_data
        
        for i, step_data in enumerate(lesson_plan):
            # Insert step - handle both old and new data formats
            # FIX: Use step_definition (singular) not step_definitions (plural)
            step_definition_value = step_data.get("step_definition", "")
            if not step_definition_value and "step_definitions" in step_data:
                # If step_definitions exists, take the first one or join them
                definitions = step_data.get("step_definitions", [])
                if isinstance(definitions, list) and definitions:
                    step_definition_value = definitions[0] if len(definitions) == 1 else " ".join(definitions)
                elif isinstance(definitions, str):
                    step_definition_value = definitions
            
            # Generate a unique step_id using uuid4
            step_id = str(uuid.uuid4())
            
            step_insert_data = {
                "step_id": step_id,  # Explicitly provide the step_id
                "lesson_id": lesson_id,
                "title": step_data.get("title", step_data.get("step", "")),
                "difficulty": step_data.get("difficulty", 0.5),
                "description": step_data.get("description", step_definition_value),
                "step_definition": step_definition_value,  # FIX: Use singular form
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
            
            # Insert skills for this step
            skills_list = step_data.get("skills", [])
            
            # Handle case where skill is stored as single skill name
            if not skills_list and step_data.get("skill"):
                skills_list = [{
                    "name": step_data.get("skill"),
                    "color": step_data.get("color", "Green"),
                    "icon_url": "",
                    "category": ""
                }]
            
            for skill_data in skills_list:
                skill_id = str(uuid.uuid4())  # Generate unique skill_id
                skill_insert_data = {
                    "skill_id": skill_id,  # Explicitly provide the skill_id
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
            
            # Insert skill metadata for this step
            metadata_list = step_data.get("skill_metadata", [])
            for meta_data in metadata_list:
                metadata_id = str(uuid.uuid4())  # Generate unique metadata_id
                meta_insert_data = {
                    "metadata_id": metadata_id,  # Explicitly provide the metadata_id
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


@router.get("/{lesson_id}/regeneration-info")
async def get_lesson_regeneration_info(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    """
    Get information about a lesson that would be useful for regeneration.
    This endpoint returns the current lesson's parameters without actually regenerating it.
    """
    try:
        existing_lesson = await storage_service.get_lesson(lesson_id)
        if not existing_lesson:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found"
            )
        
        lesson_user_id = get_lesson_attr(existing_lesson, 'user_id')
        if str(lesson_user_id) != str(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to view this lesson"
            )
        
        # Calculate current parameters
        # Handle both object and dict access patterns
        if hasattr(existing_lesson, 'steps') and existing_lesson.steps:
            steps_data = existing_lesson.steps
        elif isinstance(existing_lesson, dict) and existing_lesson.get('steps'):
            steps_data = existing_lesson.get('steps')
        else:
            steps_data = []
            
        step_count = len(steps_data) if steps_data else 0
        
        # Calculate difficulty safely
        try:
            if step_count > 0:
                if hasattr(steps_data[0], 'difficulty'):
                    # Object-style access
                    total_difficulty = sum(step.difficulty for step in steps_data)
                    preferred_blocks = list(set(step.type for step in steps_data))
                else:
                    # Dict-style access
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
            "lesson_id": lesson_id,
            "current_generation": get_lesson_attr(existing_lesson, 'lesson_generation_count', 0),
            "parameters": {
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
            },
            "current_steps": [
                {
                    "title": step.title if hasattr(step, 'title') else step.get('title', ''),
                    "type": step.type if hasattr(step, 'type') else step.get('type', ''),
                    "difficulty": step.difficulty if hasattr(step, 'difficulty') else step.get('difficulty', 0.5),
                    "time_allocated": step.time_allocated_minutes if hasattr(step, 'time_allocated_minutes') else step.get('time_allocated_minutes', 0)
                }
                for step in steps_data
            ] if steps_data else []
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting regeneration info for lesson {lesson_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get lesson regeneration info"
        )