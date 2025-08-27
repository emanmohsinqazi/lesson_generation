from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from uuid import uuid4
import random
import json
from datetime import datetime
from app.models.requests import StepRequest, AddStepRequest
from app.models.lesson import Lesson
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.services.storage_service import storage_service
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.manual_call import generate_manual_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.database.supabase_client import supabase_client
from app.models.responses import LessonResponse
from app.core.generation.learning_objective_generator import generate_learning_objective 
from pydantic import BaseModel
import asyncio

router = APIRouter(prefix="/steps", tags=["steps"])
logger = get_logger(__name__)

# Custom response model
class RemixStepResponse(BaseModel):
    message: str
    lesson: LessonResponse


async def ensure_learning_objective(lesson: dict) -> str:
    """
    Ensure lesson has a learning_objective. If null, regenerate and update DB.
    """
    if not lesson.get("learning_objective"):
        try:
            new_obj = generate_learning_objective(
                lesson_title=lesson["lesson_title"],
                topic=lesson["topic"],
                subject=lesson["subject"],
                grade=lesson["grade"],
                curriculum=lesson["curriculum"]
                
            )#lesson_title: str, topic: str, subject: str, grade: int, curriculum
            supabase_client.client.table("lessons").update(
                {"learning_objective": new_obj}
            ).eq("lesson_id", lesson["lesson_id"]).execute()
            lesson["learning_objective"] = new_obj
        except Exception as e:
            logger.warning(f"Failed to regenerate learning objective: {e}")
            lesson["learning_objective"] = None
    return lesson["learning_objective"]

@router.post("/{lesson_id}/step_regenerate/{step_id}", response_model=RemixStepResponse)
async def remix_step(
    lesson_id: str,
    step_id: str,
    current_user: str = Depends(get_current_user),
):
    lesson = await storage_service.get_lesson_by_id(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    try:
        step = await storage_service.get_step_by_id(lesson_id, step_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Step {step_id} not found for lesson {lesson_id}")

    try:
        # ✅ Always auto-generate difficulty
        difficulty = round(random.uniform(0, 1), 2)

        result = await generate_lesson_plan(
            topic=lesson.topic,
            subject=lesson.subject,
            curriculum=lesson.curriculum,
            grade=lesson.grade,
            available_time_minutes=lesson.available_time_minutes,
            step_count=1,
            difficulty=difficulty,
            program=lesson.program,
        )
        if isinstance(result, str):
            result = json.loads(result)

        new_step_data = transform_llm_output_to_lesson_response(
            result,
            {
                "topic": lesson.topic,
                "subject": lesson.subject,
                "grade": lesson.grade,
                "difficulty": difficulty,
            },
        )["steps"][0]

        # Flatten step_definition to list
        raw_def = new_step_data.get("step_definition") or new_step_data.get("description")
        step_definition = [str(d) for d in raw_def] if isinstance(raw_def, list) else [raw_def] if isinstance(raw_def, str) else []

        # Prepare updated step
        step_insert_data = {
            "step_id": step_id,
            "lesson_id": lesson_id,
            "title": new_step_data.get("title", step.title),
            "difficulty": new_step_data.get("difficulty", difficulty),
            "description": new_step_data.get("description", step.description),
            "step_definition": step_definition,
            "type": new_step_data.get("type", step.type),
            "complexity_level": new_step_data.get("complexity_level", step.complexity_level),
            "complexity_level_description": new_step_data.get("complexity_level_description", step.complexity_level_description),
            "teacher_instructions": new_step_data.get("teacher_instructions", step.teacher_instructions),
            "time_allocated_minutes": new_step_data.get("time_allocated_minutes", step.time_allocated_minutes),
            "time_rationale": new_step_data.get("time_rationale", step.time_rationale),
            "step_order": step.step_order,
        }

        # Replace old step + skills
        supabase_client.client.table("skill_metadata").delete().eq("step_id", step_id).execute()
        supabase_client.client.table("skills").delete().eq("step_id", step_id).execute()
        supabase_client.client.table("steps").delete().eq("step_id", step_id).execute()

        supabase_client.client.table("steps").insert(step_insert_data).execute()

        # Insert skills + metadata
        tasks = []
        for skill in new_step_data.get("skills", []):
            tasks.append(
                asyncio.to_thread(
                    supabase_client.client.table("skills").insert({
                        "lesson_id": lesson_id,
                        "step_id": step_id,
                        "name": skill.get("name", ""),
                        "color": skill.get("color", "Green"),
                        "icon_url": skill.get("icon_url", ""),
                        "category": skill.get("category", ""),
                    }).execute
                )
            )

        for meta in new_step_data.get("skill_metadata", []):
            tasks.append(
                asyncio.to_thread(
                    supabase_client.client.table("skill_metadata").insert({
                        "lesson_id": lesson_id,
                        "step_id": step_id,
                        "supporting_question": meta.get("supporting_question", ""),
                        "media": meta.get("media", []),
                    }).execute
                )
            )

        if tasks:
            await asyncio.gather(*tasks)

        updated_lesson = await storage_service.get_lesson_response_by_id(lesson_id, current_user)
        await ensure_learning_objective(updated_lesson)

        # ✅ FIX: Handle keywords properly - check if they're objects or dicts
        keywords = getattr(lesson, "keywords", []) or []
        updated_lesson["keywords"] = []
        
        for k in keywords:
            if hasattr(k, '__dict__'):  # If it's an object, convert to dict
                keyword_dict = {
                    "word": getattr(k, 'word', ''),
                    "definition": getattr(k, 'definition', ''),
                    "part_of_speech": getattr(k, 'part_of_speech', None) or getattr(k, 'pos', None) or "unknown",
                }
            elif isinstance(k, dict):  # If it's already a dict, use get()
                keyword_dict = {
                    "word": k.get("word", ""),
                    "definition": k.get("definition", ""),
                    "part_of_speech": k.get("part_of_speech") or k.get("pos") or "unknown",
                }
            else:  # Fallback for other types
                keyword_dict = {
                    "word": str(k),
                    "definition": "",
                    "part_of_speech": "unknown",
                }
            updated_lesson["keywords"].append(keyword_dict)

        return {"message": "Step remixed successfully", "lesson": updated_lesson}

    except Exception as e:
        logger.error("Step remix failed", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Step remix failed: {str(e)}")
@router.post("/{lesson_id}/add", response_model=RemixStepResponse)
async def add_step(
    lesson_id: str,
    current_user: str = Depends(get_current_user),
):
    lesson: Lesson = await storage_service.get_lesson_by_id(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    try:
        # ✅ Auto-generate difficulty
        difficulty = round(random.uniform(0, 1), 2)

        result = await generate_lesson_plan(
            topic=lesson.topic,
            subject=lesson.subject,
            curriculum=lesson.curriculum,
            grade=lesson.grade,
            available_time_minutes=lesson.available_time_minutes,
            step_count=1,
            difficulty=difficulty,
            program=lesson.program,
        )

        if isinstance(result, str):
            result = json.loads(result)

        new_step_data = transform_llm_output_to_lesson_response(
            result,
            {
                "topic": lesson.topic,
                "subject": lesson.subject,
                "grade": lesson.grade,
                "difficulty": difficulty,
            },
        )["steps"][0]

        raw_def = new_step_data.get("step_definition") or new_step_data.get("description")
        step_definition = [str(d) for d in raw_def] if isinstance(raw_def, list) else [raw_def] if isinstance(raw_def, str) else []

        new_step_id = str(uuid4())

        # ✅ Always add to end
        steps = lesson.steps or []
        step_order = len(steps) + 1

        step_insert_data = {
            "step_id": new_step_id,
            "lesson_id": lesson_id,
            "title": new_step_data.get("title", ""),
            "difficulty": new_step_data.get("difficulty", difficulty),
            "description": new_step_data.get("description", ""),
            "step_definition": step_definition,
            "type": new_step_data.get("type", "SayIt"),
            "complexity_level": new_step_data.get("complexity_level", "Getting Started"),
            "complexity_level_description": new_step_data.get("complexity_level_description", ""),
            "teacher_instructions": new_step_data.get("teacher_instructions", []),
            "time_allocated_minutes": new_step_data.get("time_allocated_minutes", 10),
            "time_rationale": new_step_data.get("time_rationale", ""),
            "step_order": step_order,
        }

        supabase_client.client.table("steps").insert(step_insert_data).execute()

        for skill_data in new_step_data.get("skills", []):
            supabase_client.client.table("skills").insert({
                "lesson_id": lesson_id,
                "step_id": new_step_id,
                "name": skill_data.get("name", ""),
                "color": skill_data.get("color", "Green"),
                "icon_url": skill_data.get("icon_url", ""),
                "category": skill_data.get("category", ""),
            }).execute()

        for meta_data in new_step_data.get("skill_metadata", []):
            supabase_client.client.table("skill_metadata").insert({
                "lesson_id": lesson_id,
                "step_id": new_step_id,
                "supporting_question": meta_data.get("supporting_question", ""),
                "media": meta_data.get("media", []),
            }).execute()

        updated_lesson = await storage_service.get_lesson_response_by_id(lesson_id, current_user)
        await ensure_learning_objective(updated_lesson)

        # ✅ FIX: Handle keywords properly - check if they're objects or dicts
        keywords = getattr(lesson, "keywords", []) or []
        updated_lesson["keywords"] = []
        
        for k in keywords:
            if hasattr(k, '__dict__'):  # If it's an object, convert to dict
                keyword_dict = {
                    "word": getattr(k, 'word', ''),
                    "definition": getattr(k, 'definition', ''),
                    "part_of_speech": getattr(k, 'part_of_speech', None) or getattr(k, 'pos', None) or "unknown",
                }
            elif isinstance(k, dict):  # If it's already a dict, use get()
                keyword_dict = {
                    "word": k.get("word", ""),
                    "definition": k.get("definition", ""),
                    "part_of_speech": k.get("part_of_speech") or k.get("pos") or "unknown",
                }
            else:  # Fallback for other types
                keyword_dict = {
                    "word": str(k),
                    "definition": "",
                    "part_of_speech": "unknown",
                }
            updated_lesson["keywords"].append(keyword_dict)

        return {"message": "Step added successfully", "lesson": updated_lesson}

    except Exception as e:
        logger.error("Add step failed", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Add step failed: {str(e)}")