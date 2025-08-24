from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, Optional
from uuid import uuid4
from datetime import datetime
import random
import json

from app.models.requests import StepRequest, AddStepRequest
from app.models.lesson import Lesson, Step
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.services.storage_service import storage_service
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.manual_call import generate_manual_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.database.supabase_client import supabase_client

router = APIRouter(prefix="/steps", tags=["steps"])
logger = get_logger(__name__)


@router.post("/{lesson_id}/remix/{step_id}")
async def remix_step(
    lesson_id: str,
    step_id: str,
    request: StepRequest,
    current_user: str = Depends(get_current_user),
):
    """
    Remix a single step in an existing lesson.
    """
    lesson: Lesson = await storage_service.get_lesson_by_id(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    step = await storage_service.get_step_by_id(lesson_id, step_id)
    if not step:
        raise HTTPException(status_code=404, detail="Step not found")

    try:
        # Generate step content
        if request.complexity_mode == "manual":
            difficulty = request.difficulty
            result = await generate_manual_lesson_plan(
                topic=lesson.topic,
                subject=lesson.subject,
                curriculum=lesson.curriculum,
                grade=lesson.grade,
                available_time_minutes=lesson.available_time_minutes,
                step_count=1,
                step_difficulties=[difficulty],
                program=lesson.program,
                preferred_blocks=request.preferred_blocks or [],
            )
        else:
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

        
        step_definition = new_step_data.get("step_definition")
        if isinstance(step_definition, list):
            step_definition = " ".join(str(s) for s in step_definition if s).strip()
        if not step_definition:
            step_definition = (
                new_step_data.get("description")
                or new_step_data.get("title")
                or new_step_data.get("step", "Step definition not provided.")
            )

        
        step_insert_data = {
            "step_id": step_id,
            "lesson_id": lesson_id,
            "title": new_step_data.get("title", step.title),
            "difficulty": new_step_data.get("difficulty", difficulty),
            "description": new_step_data.get("description", step_definition),
            "step_definition": step_definition,
            "type": new_step_data.get("type", step.type),
            "complexity_level": new_step_data.get(
                "complexity_level", step.complexity_level
            ),
            "complexity_level_description": new_step_data.get(
                "complexity_level_description", step.complexity_level_description
            ),
            "teacher_instructions": new_step_data.get(
                "teacher_instructions", step.teacher_instructions
            ),
            "time_allocated_minutes": new_step_data.get(
                "time_allocated_minutes", step.time_allocated_minutes
            ),
            "time_rationale": new_step_data.get(
                "time_rationale", step.time_rationale
            ),
            "step_order": step.step_order,  
        }

       
        supabase_client.client.table("skill_metadata").delete().eq("step_id", step_id).execute()
        supabase_client.client.table("skills").delete().eq("step_id", step_id).execute()
        supabase_client.client.table("steps").delete().eq("step_id", step_id).execute()

        
        supabase_client.client.table("steps").insert(step_insert_data).execute()

        
        for skill_data in new_step_data.get("skills", []):
            supabase_client.client.table("skills").insert({
                "lesson_id": lesson_id,
                "step_id": step_id,
                "name": skill_data.get("name", ""),
                "color": skill_data.get("color", "Green"),
                "icon_url": skill_data.get("icon_url", ""),
                "category": skill_data.get("category", ""),
            }).execute()

        
        for meta_data in new_step_data.get("skill_metadata", []):
            supabase_client.client.table("skill_metadata").insert({
                "lesson_id": lesson_id,
                "step_id": step_id,
                "supporting_question": meta_data.get("supporting_question", ""),
                "media": meta_data.get("media", []),
            }).execute()

        logger.info(f"Remixed step {step_id} in lesson {lesson_id}")

        
        response_step_data = step_insert_data.copy()
        response_step_data.pop("step_order", None)

        return {"message": "Step remixed successfully", "step": response_step_data}

    except Exception as e:
        logger.error("Step remix failed", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Step remix failed: {str(e)}")


@router.post("/{lesson_id}/add")
async def add_step(
    lesson_id: str,
    request: AddStepRequest,
    current_user: str = Depends(get_current_user),
):
    lesson: Lesson = await storage_service.get_lesson_by_id(lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    try:
        difficulty = request.difficulty or round(random.uniform(0, 1), 2)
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

        step_definition = new_step_data.get("step_definition")
        if isinstance(step_definition, list):
            step_definition = " ".join(str(s) for s in step_definition if s).strip()
        if not step_definition:
            step_definition = (
                new_step_data.get("description")
                or new_step_data.get("title")
                or new_step_data.get("step", "Step definition not provided.")
            )

        new_step_id = str(uuid4())

       
        if request.position and 1 <= request.position <= len(lesson.steps) + 1:
            step_order = request.position
            
            for step in sorted(lesson.steps, key=lambda s: s.step_order, reverse=True):
                if step.step_order >= step_order:
                    supabase_client.client.table("steps").update({
                        "step_order": step.step_order + 1
                    }).eq("step_id", step.step_id).execute()
        else:
            step_order = len(lesson.steps) + 1

        
        step_insert_data = {
            "step_id": new_step_id,
            "lesson_id": lesson_id,
            "title": new_step_data.get("title", ""),
            "difficulty": new_step_data.get("difficulty", difficulty),
            "description": new_step_data.get("description", step_definition),
            "step_definition": step_definition,
            "type": new_step_data.get("type", "SayIt"),
            "complexity_level": new_step_data.get("complexity_level", "Getting Started"),
            "complexity_level_description": new_step_data.get(
                "complexity_level_description", ""
            ),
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

        logger.info(f"Added new step {new_step_id} at position {step_order} to lesson {lesson_id}")

        
        response_step_data = step_insert_data.copy()
        response_step_data.pop("step_order", None)

        return {"message": "Step added successfully", "step": response_step_data}

    except Exception as e:
        logger.error("Add step failed", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail=f"Add step failed: {str(e)}")
