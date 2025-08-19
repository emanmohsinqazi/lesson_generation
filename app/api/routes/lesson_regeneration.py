# app/api/routes/lesson_regeneration.py

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional, Dict, Any, List
import uuid
from datetime import datetime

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

router = APIRouter(prefix="/lessons", tags=["lesson-regeneration"])
logger = get_logger(__name__)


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
        # Step 1: Fetch the existing lesson
        logger.info(f"Starting lesson regeneration for lesson_id: {lesson_id}")
        
        existing_lesson = await storage_service.get_lesson(lesson_id)
        if not existing_lesson:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found"
            )
        
        # Step 2: Check user ownership
        if str(existing_lesson.user_id) != str(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to regenerate this lesson"
            )
        
        # Step 3: Extract original lesson parameters
        original_step_count = len(existing_lesson.steps)
        logger.info(f"Original lesson has {original_step_count} steps")
        
        # Calculate average difficulty from existing steps
        total_difficulty = sum(step.difficulty for step in existing_lesson.steps)
        average_difficulty = total_difficulty / original_step_count if original_step_count > 0 else 0.5
        
        # Extract preferred blocks from existing steps
        preferred_blocks = list(set(step.type for step in existing_lesson.steps))
        if not preferred_blocks:
            preferred_blocks = ["SayIt", "MapIt", "BuildIt"]
        
        logger.info(f"Regenerating lesson with parameters: topic={existing_lesson.topic}, "
                   f"grade={existing_lesson.grade}, step_count={original_step_count}, "
                   f"difficulty={average_difficulty}, blocks={preferred_blocks}")
        
        # Step 4: Generate new lesson using existing logic
        new_lesson_data = await _regenerate_lesson_with_same_params(
            topic=existing_lesson.topic,
            subject=existing_lesson.subject,
            grade=existing_lesson.grade,
            curriculum=existing_lesson.curriculum,
            step_count=original_step_count,
            difficulty=average_difficulty,
            available_time_minutes=existing_lesson.available_time_minutes,
            preferred_blocks=preferred_blocks,
            program=existing_lesson.program,
            learning_objective=existing_lesson.learning_objective
        )
        
        # Step 5: Increment generation count
        new_generation_count = existing_lesson.lesson_generation_count + 1
        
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
    learning_objective: str = ""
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
        
        # Step 5: Generate new unique lesson title
        new_lesson_title = generate_unique_lesson_title(
            topic=topic,
            subject=subject,
            grade=int(grade) if grade.isdigit() else 5,
            steps=enhanced_lesson.get("lesson_plan", [])
        )
        enhanced_lesson["lesson_title"] = new_lesson_title
        
        logger.info(f"Generated new lesson with title: {new_lesson_title}")
        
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
    current_user:str
) -> LessonResponse:
    """
    Update the existing lesson with new generated data while preserving metadata.
    """
    try:
        # Transform the new lesson data to the expected format
        request_meta = {
            "topic": original_lesson.topic,
            "grade": original_lesson.grade,
            "subject": original_lesson.subject,
            "curriculum": original_lesson.curriculum,
            "difficulty": sum(step.difficulty for step in original_lesson.steps) / len(original_lesson.steps),
            "program": original_lesson.program,
            "learning_objective": original_lesson.learning_objective,
            "lesson_no": original_lesson.lesson_no  # Add lesson_no to request_meta
        }
        
        # The lesson_title should already be in new_lesson_data from the generation process
        # If not, ensure it's there
        if "lesson_title" not in new_lesson_data:
            new_lesson_data["lesson_title"] = f"Regenerated {original_lesson.topic}"
        
        transformed_lesson = transform_llm_output_to_lesson_response(
            new_lesson_data, 
            request_meta
        )
        
        # Fetch PD resources if needed
        pd_resources = []
        pd_resources_pdfs = []
        pd_resources_with_scores = []
        pd_resources_pdfs_with_scores = []
        
        try:
            if original_lesson.learning_objective:
                resource_data = get_pd_resource_url_with_learning_objective(
                    original_lesson.learning_objective
                )
            else:
                resource_data = get_pd_resource_url(original_lesson.topic, original_lesson.subject)
            
            # Extract data from the returned dictionary
            pd_resources = resource_data.get("pd_resources", [])
            pd_resources_pdfs = resource_data.get("pd_resources_pdfs", [])
            pd_resources_with_scores = resource_data.get("pd_resources_with_scores", [])
            pd_resources_pdfs_with_scores = resource_data.get("pd_resources_pdfs_with_scores", [])
            
        except Exception as e:
            logger.warning(f"Failed to fetch PD resources for regenerated lesson: {str(e)}")
        
        # Prepare update data
        update_data = {
            "lesson_title": transformed_lesson["lesson_title"],
            "lesson_generation_count": generation_count,
            "pd_resources": pd_resources,
            "pd_resources_pdfs": pd_resources_pdfs,
            "pd_resources_with_scores": pd_resources_with_scores,
            "pd_resources_pdfs_with_scores": pd_resources_pdfs_with_scores,
            "keywords": transformed_lesson.get("keywords", []),
            "updated_at": datetime.utcnow().isoformat()
        }
        # Update lesson in database
        success = await storage_service.update_lesson(lesson_id, str(current_user), update_data)
        
        if not success:
            raise Exception("Failed to update lesson in database")
        
        # Delete old steps and create new ones
        await _replace_lesson_steps(lesson_id, new_lesson_data)
        
        # Return the updated lesson response
        response = LessonResponse(
            lesson_id=lesson_id,
            user_id=str(original_lesson.user_id),  # Add missing user_id
            organization_id=original_lesson.organization_id,  # Add missing organization_id
            available_time_minutes=original_lesson.available_time_minutes,  # Add missing field
            lesson_generation_count=generation_count,  # Add missing field
            topic=original_lesson.topic,
            subject=original_lesson.subject,
            grade=original_lesson.grade,
            curriculum=original_lesson.curriculum,
            difficulty=request_meta["difficulty"],
            blocks=transformed_lesson["blocks"],
            metadata=transformed_lesson["metadata"],
            program=original_lesson.program,
            learning_objective=original_lesson.learning_objective,
            lesson_title=transformed_lesson["lesson_title"],
            lesson_no=original_lesson.lesson_no,
            pd_resources=pd_resources,
            pd_resources_pdfs=pd_resources_pdfs,
            steps=transformed_lesson.get("steps", []),  # Add missing steps field
            keywords=[
                {"word": kw["word"], "definition": kw.get("definition", "")} 
                if isinstance(kw, dict) else {"word": str(kw), "definition": ""}
                for kw in transformed_lesson.get("keywords", [])
            ],  # Fix keyword format
            generated_at=datetime.utcnow().isoformat()
        )
        
        return response
        
        return response
        
    except Exception as e:
        logger.error(f"Error updating lesson data: {str(e)}")
        raise


async def _replace_lesson_steps(lesson_id: str, new_steps: List[Dict[str, Any]]):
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
        lesson_plan = new_steps.get("lesson_plan", []) if isinstance(new_steps, dict) else new_steps
        
        for i, step_data in enumerate(lesson_plan):
            # Insert step - handle both old and new data formats
            step_insert_data = {
                "lesson_id": lesson_id,
                "title": step_data.get("title", step_data.get("step", "")),
                "difficulty": step_data.get("difficulty", 0.5),
                "description": step_data.get("description", step_data.get("step_definition", "")),
                "step_definitions": step_data.get("step_definitions", [step_data.get("step_definition", "")]),
                "type": step_data.get("type", step_data.get("block", "SayIt")),
                "complexity_level": step_data.get("complexity_level", step_data.get("color_level", "Getting Started")),
                "complexity_level_description": step_data.get("complexity_level_description", ""),
                "teacher_instructions": step_data.get("teacher_instructions", []),
                "time_allocated_minutes": step_data.get("time_allocated_minutes", step_data.get("time_allocated", 10)),
                "time_rationale": step_data.get("time_rationale", ""),
                "step_order": i + 1
            }
            
            step_response = supabase_client.client.table("steps").insert(step_insert_data).execute()
            step_id = step_response.data[0]["step_id"]
            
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
                skill_insert_data = {
                    "lesson_id": lesson_id,
                    "step_id": step_id,
                    "name": skill_data.get("name", skill_data.get("skill", "")),
                    "color": skill_data.get("color", "Green"),
                    "icon_url": skill_data.get("icon_url", ""),
                    "category": skill_data.get("category", "")
                }
                supabase_client.client.table("skills").insert(skill_insert_data).execute()
            
            # Insert skill metadata for this step
            metadata_list = step_data.get("skill_metadata", [])
            for meta_data in metadata_list:
                meta_insert_data = {
                    "lesson_id": lesson_id,
                    "step_id": step_id,
                    "supporting_question": meta_data.get("supporting_question", ""),
                    "media": meta_data.get("media", [])
                }
                supabase_client.client.table("skill_metadata").insert(meta_insert_data).execute()
        
        step_count = len(lesson_plan) if lesson_plan else len(new_steps)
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
        
        if existing_lesson.user_id != current_user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to view this lesson"
            )
        
        # Calculate current parameters
        step_count = len(existing_lesson.steps)
        average_difficulty = sum(step.difficulty for step in existing_lesson.steps) / step_count if step_count > 0 else 0.5
        preferred_blocks = list(set(step.type for step in existing_lesson.steps))
        
        return {
            "lesson_id": lesson_id,
            "current_generation": existing_lesson.lesson_generation_count,
            "parameters": {
                "topic": existing_lesson.topic,
                "subject": existing_lesson.subject,
                "grade": existing_lesson.grade,
                "curriculum": existing_lesson.curriculum,
                "step_count": step_count,
                "average_difficulty": average_difficulty,
                "available_time_minutes": existing_lesson.available_time_minutes,
                "preferred_blocks": preferred_blocks,
                "program": existing_lesson.program,
                "learning_objective": existing_lesson.learning_objective
            },
            "current_steps": [
                {
                    "title": step.title,
                    "type": step.type,
                    "difficulty": step.difficulty,
                    "time_allocated": step.time_allocated_minutes
                }
                for step in existing_lesson.steps
            ]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting regeneration info for lesson {lesson_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get lesson regeneration info"
        )