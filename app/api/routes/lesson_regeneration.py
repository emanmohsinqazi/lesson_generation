from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional, Dict, Any, List
from datetime import datetime
import uuid

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.services.storage_service import storage_service
from app.core.generation.First_call import generate_initial_lesson
from app.core.generation.enrich_steps import enrich_steps
from app.core.generation.build_enhanced_lecture import enhance_lesson_with_teacher_instructions
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.core.generation.lesson_generator import generate_unique_lesson_title
from app.core.generation.get_resources_url import (
    get_pd_resource_url,
    get_pd_resource_url_with_learning_objective,
)
from app.models.lesson import Lesson, PDResources
from app.config import settings
from fastapi.concurrency import run_in_threadpool
from openai import OpenAI

router = APIRouter(prefix="/lessons", tags=["lesson-regeneration"])
logger = get_logger(__name__)
client = OpenAI(api_key=settings.openai_api_key)


def _get_keyword_definition_sync(keyword: str) -> str:
    """
    Synchronous helper to generate keyword definition using OpenAI Chat API.
    """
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
    """ Async wrapper to run the synchronous OpenAI call in a threadpool. """
    return await run_in_threadpool(_get_keyword_definition_sync, keyword)


@router.post("/{lesson_id}/regenerate", response_model=LessonResponse)
async def regenerate_lesson(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user),
):
    """
    Regenerate an existing lesson with the same parameters but new content.
    """
    try:
        logger.info(f"Starting lesson regeneration for lesson_id: {lesson_id}")

        existing_lesson = await storage_service.get_lesson(lesson_id)
        if not existing_lesson:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found",
            )

        if str(existing_lesson.user_id) != str(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to regenerate this lesson",
            )

        original_step_count = len(existing_lesson.steps)
        total_difficulty = sum(step.difficulty for step in existing_lesson.steps)
        average_difficulty = (
            total_difficulty / original_step_count if original_step_count > 0 else 0.5
        )
        preferred_blocks = list(set(step.type for step in existing_lesson.steps)) or [
            "SayIt",
            "MapIt",
            "BuildIt",
        ]

        logger.info(
            f"Regenerating lesson: topic={existing_lesson.topic}, grade={existing_lesson.grade}, "
            f"steps={original_step_count}, difficulty={average_difficulty}, blocks={preferred_blocks}"
        )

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
            learning_objective=existing_lesson.learning_objective,
        )

        new_generation_count = existing_lesson.lesson_generation_count + 1

        updated_lesson_data = await _update_lesson_with_new_data(
            lesson_id=lesson_id,
            user_id=current_user,
            new_lesson_data=new_lesson_data,
            generation_count=new_generation_count,
            original_lesson=existing_lesson,
            current_user=current_user,
        )

        logger.info(
            f"Successfully regenerated lesson {lesson_id} (generation #{new_generation_count})"
        )

        return updated_lesson_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error regenerating lesson {lesson_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to regenerate lesson: {str(e)}",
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
) -> Dict[str, Any]:

    async def _generate_learning_objective_if_missing(
        topic: str, subject: str, grade: str, curriculum: str
    ) -> str:
        """Generate a learning objective if not provided."""
        if learning_objective and learning_objective != []:
            return learning_objective
        prompt = f"Generate a concise learning objective for a {grade} grade {subject} lesson on '{topic}'."
        try:
            # Reuse the synchronous OpenAI call in a threadpool
            lo = await run_in_threadpool(_get_keyword_definition_sync, prompt)
            return lo or "Learning objective not provided"
        except Exception:
            return "Learning objective not provided"

    try:
        # Ensure learning objective is always set
        final_learning_objective = await _generate_learning_objective_if_missing(
            topic, subject, grade, curriculum
        )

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
            learning_objective=final_learning_objective,
        )

        skill_color_list = [
            {"step": step["step"], "skill": step.get("skill", ""), "color": step.get("color", "Green")}
            for step in initial_lesson["steps"]
        ]

        enriched_data = enrich_steps(skill_color_list)
        enhanced_lesson = enhance_lesson_with_teacher_instructions(
            initial_lesson, enriched_data
        )

        new_lesson_title = generate_unique_lesson_title(
            topic=topic,
            subject=subject,
            grade=int(grade) if grade.isdigit() else 5,
            steps=enhanced_lesson.get("lesson_plan", []),
        )
        enhanced_lesson["lesson_title"] = new_lesson_title
        enhanced_lesson["learning_objective"] = final_learning_objective  # ✅ include in lesson

        logger.info(f"Generated new lesson title: {new_lesson_title}")
        logger.info(f"Generated learning objective: {final_learning_objective}")

        return enhanced_lesson

    except Exception as e:
        logger.error(f"Lesson generation pipeline error: {str(e)}")
        raise



async def _update_lesson_with_new_data(
    lesson_id: str,
    user_id: str,
    new_lesson_data: Dict[str, Any],
    generation_count: int,
    original_lesson: Lesson,
    current_user: str,
) -> LessonResponse:

    async def _normalize_keywords(keywords: List[Any]) -> List[Dict[str, str]]:
        out = []
        for kw in keywords or []:
            word = ""
            definition = ""
            if isinstance(kw, dict):
                word = kw.get("word") or kw.get("name") or str(kw)
                definition = kw.get("definition", "")
            else:
                word = str(kw)

            if not definition:
                definition = await get_keyword_definition(word)

            out.append({"word": word, "definition": definition})
        return out

    async def _ensure_learning_objective(
        lesson_title: str, topic: str, subject: str, grade: str, curriculum: str
    ) -> str:
        """Generate a learning objective if missing."""
        prompt = f"Generate a concise learning objective for a {grade} grade {subject} lesson on '{topic}'."
        try:
            response = await run_in_threadpool(_get_keyword_definition_sync, prompt)
            return response or "Learning objective not provided"
        except Exception:
            return "Learning objective not provided"

    try:
        avg_difficulty = (
            sum(step.difficulty for step in original_lesson.steps) / len(original_lesson.steps)
            if original_lesson.steps else 0.5
        )

        request_meta = {
            "topic": original_lesson.topic,
            "grade": original_lesson.grade,
            "subject": original_lesson.subject,
            "curriculum": original_lesson.curriculum,
            "difficulty": avg_difficulty,
            "program": original_lesson.program,
            "learning_objective": original_lesson.learning_objective,
            "lesson_no": original_lesson.lesson_no,
        }

        if "lesson_title" not in new_lesson_data:
            new_lesson_data["lesson_title"] = f"Regenerated {original_lesson.topic}"

        transformed_lesson = transform_llm_output_to_lesson_response(
            new_lesson_data, request_meta
        )

        # ✅ Ensure learning objective is always populated
        learning_obj = original_lesson.learning_objective
        if not learning_obj or learning_obj == []:
            learning_obj = await _ensure_learning_objective(
                lesson_title=transformed_lesson.get("lesson_title", original_lesson.topic),
                topic=original_lesson.topic,
                subject=original_lesson.subject,
                grade=original_lesson.grade,
                curriculum=original_lesson.curriculum,
            )

        # ✅ Wrap PD resources in PDResources schema
        try:
            if learning_obj:
                resource_data = get_pd_resource_url_with_learning_objective(learning_obj)
            else:
                resource_data = get_pd_resource_url(original_lesson.topic, original_lesson.subject)

            pd_resources = PDResources(
                links=resource_data.get("pd_resources", []),
                pdfs=resource_data.get("pd_resources_pdfs", []),
                links_with_scores=resource_data.get("pd_resources_with_scores", []),
                pdfs_with_scores=resource_data.get("pd_resources_pdfs_with_scores", []),
            )
        except Exception as e:
            logger.warning(f"PD resource fetch failed: {str(e)}")
            pd_resources = PDResources(
                links=[], pdfs=[], links_with_scores=[], pdfs_with_scores=[]
            )

        normalized_keywords = await _normalize_keywords(transformed_lesson.get("keywords", []))

        # ✅ Update DB with dict version of pd_resources
        update_data = {
            "lesson_title": transformed_lesson["lesson_title"],
            "lesson_generation_count": generation_count,
            "pd_resources": pd_resources.dict(),
            "keywords": normalized_keywords,
            "learning_objective": learning_obj,
            "updated_at": datetime.utcnow().isoformat(),
        }

        success = await storage_service.update_lesson(lesson_id, str(current_user), update_data)
        if not success:
            raise Exception("DB update failed")

        structured_steps = await _replace_lesson_steps(lesson_id, new_lesson_data)
        return LessonResponse(
    lesson_id=lesson_id,
    user_id=str(original_lesson.user_id),
    organization_id=original_lesson.organization_id,
    available_time_minutes=original_lesson.available_time_minutes,
    lesson_generation_count=generation_count,
    topic=original_lesson.topic,
    subject=original_lesson.subject,
    grade=original_lesson.grade,
    curriculum=original_lesson.curriculum,
    difficulty=avg_difficulty,
    blocks=transformed_lesson["blocks"],
    metadata=transformed_lesson["metadata"],
    program=original_lesson.program,
    learning_objective=learning_obj,
    lesson_title=transformed_lesson["lesson_title"],
    lesson_no=original_lesson.lesson_no,
    steps=structured_steps,
    generated_at=datetime.utcnow().isoformat(),
    keywords=normalized_keywords,
    pd_resources=pd_resources.dict(),
        )

    except Exception as e:
        logger.error(f"Update lesson error: {str(e)}")
        raise

async def _replace_lesson_steps(lesson_id: str, new_steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Replace lesson steps in DB and return fully structured steps for response.
    """
    from app.database.supabase_client import supabase_client

    supabase_client.client.table("skill_metadata").delete().eq("lesson_id", lesson_id).execute()
    supabase_client.client.table("skills").delete().eq("lesson_id", lesson_id).execute()
    supabase_client.client.table("steps").delete().eq("lesson_id", lesson_id).execute()

    lesson_plan = new_steps.get("lesson_plan", []) if isinstance(new_steps, dict) else new_steps
    structured_steps = []

    for i, step_data in enumerate(lesson_plan):
        step_definition = step_data.get("step_definition")
        if isinstance(step_definition, list):
            step_definition = " ".join(str(s) for s in step_definition if s).strip()
        if not step_definition:
            step_definition = (
                step_data.get("description")
                or step_data.get("title")
                or step_data.get("step", "Step definition not provided.")
            )

        step_id = str(uuid.uuid4())
        step_insert_data = {
            "step_id": step_id,
            "lesson_id": lesson_id,
            "title": step_data.get("title", step_data.get("step", "")),
            "difficulty": step_data.get("difficulty", 0.5),
            "description": step_data.get("description", step_definition),
            "step_definition": step_definition,
            "type": step_data.get("type", step_data.get("block", "SayIt")),
            "complexity_level": step_data.get("complexity_level", step_data.get("color_level", "Getting Started")),
            "complexity_level_description": step_data.get("complexity_level_description", ""),
            "teacher_instructions": step_data.get("teacher_instructions", []),
            "time_allocated_minutes": step_data.get("time_allocated_minutes", step_data.get("time_allocated", 10)),
            "time_rationale": step_data.get("time_rationale", ""),
            "step_order": i + 1,
        }
        supabase_client.client.table("steps").insert(step_insert_data).execute()

        # Insert skills
        skills_list = step_data.get("skills", [])
        skill_responses = []
        for skill in skills_list:
            skill_entry = {
                "lesson_id": lesson_id,
                "step_id": step_id,
                "name": skill.get("name", skill.get("skill", "")),
                "color": skill.get("color", "Green"),
                "icon_url": skill.get("icon_url", ""),
                "category": skill.get("category", ""),
            }
            supabase_client.client.table("skills").insert(skill_entry).execute()
            skill_responses.append(skill_entry)

        # Insert skill_metadata
        meta_list = step_data.get("skill_metadata", [])
        meta_responses = []
        for meta in meta_list:
            meta_entry = {
                "lesson_id": lesson_id,
                "step_id": step_id,
                "supporting_question": meta.get("supporting_question", ""),
                "media": meta.get("media", []),
            }
            supabase_client.client.table("skill_metadata").insert(meta_entry).execute()
            meta_responses.append(meta_entry)

        step_insert_data["skills"] = skill_responses
        step_insert_data["skill_metadata"] = meta_responses
        structured_steps.append(step_insert_data)

    logger.info(f"Replaced {len(structured_steps)} steps for lesson {lesson_id}")
    return structured_steps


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