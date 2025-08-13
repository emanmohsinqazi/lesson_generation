from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
from uuid import uuid4
import json
import random
from datetime import datetime

from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.models.lesson import Lesson
from app.core.generation.manual_call import generate_manual_lesson_plan
from app.core.generation.get_resources_url import get_pd_resource_url

router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)

async def _save_adaptive_lesson_plan(
    lesson_id: str,
    request: LessonRequest,
    blocks: List[LessonBlock],
    metadata: LessonMetadata,
    user_id: str,
    steps: List[dict],
    topic: str,
    lesson_count: int,
    lesson_title: str,
    lesson_no: int,
    pd_resources: Optional[List[str]] = None,
    pd_resources_pdfs: Optional[List[str]] = None,
    keywords: Optional[List[dict]] = None
):
    for i, step in enumerate(steps):
        step["step_order"] = i + 1
        ti = step.get("teacher_instructions", [])
        step["teacher_instructions"] = [
            item["text"] if isinstance(item, dict) and "text" in item else str(item)
            for item in ti
        ] if isinstance(ti, list) else []
        si = step.get("student_instructions", [])
        step["student_instructions"] = [
            item["text"] if isinstance(item, dict) and "text" in item else str(item)
            for item in si
        ] if isinstance(si, list) else []
        definitions = step.get("step_definitions", [])
        step["step_definitions"] = " ".join([
            item["text"] if isinstance(item, dict) and "text" in item else str(item)
            for item in definitions
        ]).strip() if isinstance(definitions, list) else str(definitions).strip()
        for skill in step.get("skills", []):
            if isinstance(skill.get("pd_resources"), str):
                skill["pd_resources"] = [skill["pd_resources"]]
            elif not skill.get("pd_resources"):
                skill["pd_resources"] = []

            if isinstance(skill.get("pd_resources_pdfs"), str):
                skill["pd_resources_pdfs"] = [skill["pd_resources_pdfs"]]
            elif not skill.get("pd_resources_pdfs"):
                skill["pd_resources_pdfs"] = []

    lesson = Lesson(
        lesson_id=lesson_id,
        user_id=user_id,
        grade=request.grade,
        subject=request.subject,
        organization_id=request.organization_id,
        curriculum=request.curriculum,
        available_time_minutes=request.available_time_minutes,
        program=request.program,
        learning_objective=request.learning_objective,
        topic=topic,
        lesson_generation_count=lesson_count,
        steps=steps,
        lesson_title=lesson_title,
        lesson_no=lesson_no,
        pd_resources=pd_resources or [],
        pd_resources_pdfs=pd_resources_pdfs or [],
        keywords=keywords or []
    )

    await storage_service.save_lesson(lesson)



@router.post("/generatePlan", response_model=List[LessonResponse])
async def generate_lesson_plan_route(
    request: LessonRequest,
    current_user: str = Depends(get_current_user)
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication failed or token is missing")

    if not request.program:
        raise HTTPException(status_code=400, detail="'program' is required.")

    existing_lesson = await storage_service.get_lesson_by_user_and_topic(
        user_id=str(current_user),
        topic=request.topic.strip().lower()
    )
    if existing_lesson:
        raise HTTPException(
            status_code=400,
            detail=f"You've already generated lessons on '{request.topic.strip()}'. Please choose a new topic."
        )

    if request.lesson_generation_count > 5:
        raise HTTPException(status_code=400, detail="Maximum allowed lessons is 5")
    if request.step_count > 6:
        raise HTTPException(status_code=400, detail="Maximum allowed steps is 6")
    if request.complexity_mode == "automatic" and request.difficulty not in (None, 0.5):
        raise HTTPException(
            status_code=400,
            detail="Do not set 'difficulty' manually when complexity_mode is 'automatic'."
        )

    all_responses = []

    for i in range(request.lesson_generation_count):
        topic = request.topic.strip()

        if request.complexity_mode == "manual":
            if not request.step_difficulties or len(request.step_difficulties) < request.lesson_generation_count:
                raise HTTPException(status_code=400, detail="Provide step_difficulties for each lesson in manual mode.")
            step_difficulties = request.step_difficulties[i]
            if len(step_difficulties) != request.step_count:
                raise HTTPException(
                    status_code=400,
                    detail=f"step_difficulties length ({len(step_difficulties)}) must match step_count ({request.step_count})."
                )
            avg_difficulty = round(sum(step_difficulties) / len(step_difficulties), 2)
            result = await generate_manual_lesson_plan(
                topic=topic,
                subject=request.subject,
                curriculum=request.curriculum,
                grade=request.grade,
                available_time_minutes=request.available_time_minutes,
                step_count=request.step_count,
                preferred_blocks=",".join(request.preferred_blocks) if request.preferred_blocks else "",
                step_difficulties=step_difficulties,
                program=request.program
            )
        else:
            step_difficulties = [round(random.uniform(0, 1), 2) for _ in range(request.step_count)]
            avg_difficulty = round(sum(step_difficulties) / len(step_difficulties), 2)
            result = await generate_lesson_plan(
                topic=topic,
                subject=request.subject,
                grade=request.grade,
                difficulty=avg_difficulty,
                step_count=request.step_count,
                program=request.program,
                curriculum=request.curriculum,
                preferred_blocks=",".join(request.preferred_blocks) if request.preferred_blocks else "",
                available_time_minutes=request.available_time_minutes
            )

        if not result:
            raise HTTPException(status_code=500, detail="Lesson generation failed.")
        if isinstance(result, str):
            result = json.loads(result)
        if not isinstance(result, dict):
            raise HTTPException(status_code=500, detail="Unexpected result format for lesson.")

        result = transform_llm_output_to_lesson_response(result, {
            **request.dict(),
            "difficulty": avg_difficulty,
            "step_difficulties": step_difficulties
        })

        lesson_id = str(uuid4())
        lesson_title = result.get("lesson_title", f"Lesson on {topic}")
        lesson_no = i + 1
        all_keywords = set()
        all_pd_resources = set()
        all_pd_resources_pdfs = set()
        all_pd_resources_with_scores = []
        all_pd_resources_pdfs_with_scores = []

        for step in result.get("steps", []):
            
            all_keywords.update(step.get("keywords", []))
            step.pop("keywords", None) 
            for skill in step.get("skills", []):
                for url in skill.get("pd_resources", []):
                    all_pd_resources.add(url)
                    all_pd_resources_with_scores.append({
                        "url": url,
                        "score": skill.get("pd_resources_score", 0)
                    })
                for pdf_url in skill.get("pd_resources_pdfs", []):
                    all_pd_resources_pdfs.add(pdf_url)
                    all_pd_resources_pdfs_with_scores.append({
                        "url": pdf_url,
                        "score": skill.get("pd_resources_pdfs_score", 0)
                    })
                skill["pd_resources"] = []
                skill["pd_resources_pdfs"] = []
        try:
            resource_urls = get_pd_resource_url(topic=topic, subject=request.subject)
            all_pd_resources.update(resource_urls.get("pd_resources", []))
            all_pd_resources_pdfs.update(resource_urls.get("pd_resources_pdfs", []))
            all_pd_resources_with_scores.extend(resource_urls.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(resource_urls.get("pd_resources_pdfs_with_scores", []))
        except Exception as e:
            logger.warning("PD resource retrieval failed", extra={"topic": topic, "subject": request.subject, "error": str(e)})

        pd_resources_list = list(all_pd_resources)
        pd_resources_pdfs_list = list(all_pd_resources_pdfs)

        await _save_adaptive_lesson_plan(
            lesson_id=lesson_id,
            request=request,
            blocks=result["blocks"],
            metadata=result["metadata"],
            user_id=str(current_user),
            steps=result.get("steps", []),
            topic=topic,
            lesson_count=request.lesson_generation_count,
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_list,
            pd_resources_pdfs=pd_resources_pdfs_list,
            keywords=list(all_keywords)
        )

        response_item = LessonResponse(
            lesson_id=lesson_id,
            user_id=str(current_user),
            organization_id=request.organization_id,
            available_time_minutes=request.available_time_minutes,
            lesson_generation_count=request.lesson_generation_count,
            steps=result.get("steps", []),
            topic=topic,
            subject=request.subject,
            grade=request.grade,
            curriculum=request.curriculum,
            difficulty=avg_difficulty,
            blocks=result["blocks"],
            metadata=result["metadata"],
            program=request.program,
            learning_objective=request.learning_objective,
            generated_at=datetime.utcnow(),
            scaffolds=result.get("scaffolds", []),
            scaffold_resources=result.get("scaffold_resources", []),
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_list,
            pd_resources_pdfs=pd_resources_pdfs_list,
            pd_resources_with_scores=all_pd_resources_with_scores,
            pd_resources_pdfs_with_scores=all_pd_resources_pdfs_with_scores,
            keywords=list(all_keywords)
        )

        all_responses.append(response_item)

    return all_responses


@router.get("/all", response_model=List[LessonResponse])
async def get_all_lessons_for_user(
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        lessons = await storage_service.get_user_lessons(current_user)
        return [
            LessonResponse(
                lesson_id=lesson.lesson_id,
                topic=lesson.topic,
                subject=lesson.subject,
                grade=lesson.grade,
                curriculum=lesson.curriculum,
                difficulty=None,
                blocks=[],
                metadata={},
                program=lesson.program,
                learning_objective=lesson.learning_objective,
                lesson_title=lesson.lesson_title,
                lesson_no=lesson.lesson_no,
                pd_resources=lesson.pd_resources,
                pd_resources_pdfs=lesson.pd_resources_pdfs,
                keywords=getattr(lesson, "keywords", [])
            )
            for lesson in lessons
        ]
    except Exception as e:
        logger.error("Error retrieving lessons", extra={"error": str(e)})
        raise HTTPException(status_code=500, detail="Failed to retrieve lessons")
