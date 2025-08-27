
from fastapi import APIRouter, Depends, HTTPException
from typing import Optional, List
from uuid import uuid4
import json
from datetime import datetime
from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock, PDResources
from app.dependencies import get_current_user
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.models.lesson import Lesson, Step
from app.core.generation.manual_call import generate_manual_lesson_plan
from app.core.generation.get_resources_url import get_pd_resource_url_with_learning_objective
from app.core.generation.learning_objective_generator import generate_learning_objective
from openai import OpenAI
from fastapi.concurrency import run_in_threadpool
import os
import uuid
from fastapi.encoders import jsonable_encoder
router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)
from app.config import settings
client = OpenAI(api_key=settings.openai_api_key)

image_desc_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\image_descriptions.json"
pdf_desc_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\pdf_descriptions_short.json"

with open(image_desc_path, "r", encoding="utf-8") as f:
    image_descriptions = json.load(f)
with open(pdf_desc_path, "r", encoding="utf-8") as f:
    pdf_descriptions = json.load(f)

image_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                   for item in image_descriptions}
pdf_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                 for item in pdf_descriptions}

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
    pd_resources: Optional[List[dict]] = None,
    pd_resources_pdfs: Optional[List[dict]] = None,
    pd_resources_with_scores: Optional[List[dict]] = None,
    pd_resources_pdfs_with_scores: Optional[List[dict]] = None,
    keywords: Optional[List[dict]] = None
):
    """Save lesson plan to storage with proper data cleaning"""
    for i, step in enumerate(steps):
        step["step_order"] = i + 1
        ti = step.get("teacher_instructions", [])
        step["teacher_instructions"] = [
            item["text"] if isinstance(item, dict) and "text" in item else str(item)
            for item in ti
        ] if isinstance(ti, list) else []
        step.pop("student_instructions", None)
        for skill in step.get("skills", []):
            skill.pop("pd_resources", None)
            skill.pop("pd_resources_pdfs", None)
            skill.pop("pd_resources_score", None)
            skill.pop("pd_resources_pdfs_score", None)
            skill.pop("step_definitions", None)
    
    pd_resources = pd_resources or []
    pd_resources_pdfs = pd_resources_pdfs or []
    pd_resources_with_scores = pd_resources_with_scores or []
    pd_resources_pdfs_with_scores = pd_resources_pdfs_with_scores or []
    
    safe_keywords = []
    if keywords:
        for kw in keywords:
            word = kw.get("word") or ""
            definition = kw.get("definition") or ""
            part_of_speech = kw.get("part_of_speech") or ""
            safe_keywords.append({"word": word, "definition": definition, "part_of_speech": part_of_speech})
    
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
        pd_resources=pd_resources,
        pd_resources_pdfs=pd_resources_pdfs,
        pd_resources_with_scores=pd_resources_with_scores,
        pd_resources_pdfs_with_scores=pd_resources_pdfs_with_scores,
        keywords=safe_keywords
    )

    await storage_service.save_lesson(lesson)
    logger.info(f"Saved lesson {lesson_title} with {len(safe_keywords)} keywords")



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
    """
    Synchronous helper to classify part of speech (noun, verb, adjective, etc.)
    """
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

    responses = []

    
    all_pd_resources_img_with_scores = []
    all_pd_resources_pdfs_with_scores = []

    
    if request.learning_objective:
        try:
            shared_resource_urls = get_pd_resource_url_with_learning_objective(
                learning_objective=request.learning_objective
            )
            all_pd_resources_img_with_scores.extend(shared_resource_urls.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(shared_resource_urls.get("pd_resources_pdfs_with_scores", []))
        except Exception as e:
            logger.warning("PD resource fetch failed with provided objective", extra={"error": str(e)})


    for lesson_no in range(1, request.lesson_generation_count + 1):
        lesson_id = str(uuid4())
        topic = request.topic.strip()
        difficulty = 0.5 if request.complexity_mode == "automatic" else request.difficulty or 0.5
        step_difficulties = [difficulty] * request.step_count
        if request.complexity_mode == "manual":
            result = await generate_manual_lesson_plan(
                topic=topic,
                subject=request.subject,
                grade=request.grade,
                step_difficulties=step_difficulties,
                step_count=request.step_count,
                available_time_minutes=request.available_time_minutes,
                curriculum=request.curriculum,
                preferred_blocks=request.preferred_blocks,
                program=request.program,
                learning_objective=request.learning_objective
            )
        else:
            result = await generate_lesson_plan(
                topic=topic,
                subject=request.subject,
                grade=request.grade,
                difficulty=difficulty,
                step_count=request.step_count,
                available_time_minutes=request.available_time_minutes,
                curriculum=request.curriculum,
                preferred_blocks=request.preferred_blocks,
                program=request.program,
                learning_objective=request.learning_objective
            )

        if not result:
            raise HTTPException(status_code=500, detail="Failed to generate lesson plan")

        result = transform_llm_output_to_lesson_response(result, {
            **request.dict(),
            "difficulty": difficulty,
            "step_difficulties": step_difficulties
        })

        lesson_title = result.get("lesson_title", f"Lesson on {topic}")
        current_learning_objective = request.learning_objective or result.get("learning_objective")
        if not current_learning_objective:
            try:
                current_learning_objective = generate_learning_objective(
                    lesson_title=lesson_title,
                    topic=topic,
                    subject=request.subject,
                    grade=request.grade,
                    curriculum=request.curriculum
                )
                resource_urls = get_pd_resource_url_with_learning_objective(
                    learning_objective=current_learning_objective
                )
                all_pd_resources_img_with_scores.extend(resource_urls.get("pd_resources_with_scores", []))
                all_pd_resources_pdfs_with_scores.extend(resource_urls.get("pd_resources_pdfs_with_scores", []))
            except Exception as e:
                logger.warning("Objective/PD fetch failed", extra={"error": str(e)})
                current_learning_objective = ""

        # --- enrich keywords with definitions + part of speech ---
        keywords_list = []
        for kw in result.get("keywords", []):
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
        await _save_adaptive_lesson_plan(
            lesson_id=lesson_id,
            request=request,
            blocks=result.get("blocks", []),
            metadata=result.get("metadata", {}),
            user_id=str(current_user),
            steps=result.get("steps", []),
            topic=topic,
            lesson_count=request.lesson_generation_count,
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_obj,
            keywords=keywords_list 
        )
        responses.append(LessonResponse(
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
            difficulty=difficulty,
            blocks=result.get("blocks", []),
            metadata=result.get("metadata", {}),
            program=request.program,
            learning_objective=current_learning_objective,
            generated_at=datetime.utcnow(),
            scaffolds=result.get("scaffolds", []),
            scaffold_resources=result.get("scaffold_resources", []),
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_obj,
            keywords=keywords_list
        ))

    return responses


@router.get("/{lesson_id}", response_model=LessonResponse)
async def get_lesson_by_id(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        lesson = await storage_service.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

        # dict-style access
        if lesson.get("user_id") != current_user:
            raise HTTPException(status_code=403, detail="Access denied")

        return LessonResponse(
            lesson_id=lesson.get("lesson_id"),
            user_id=lesson.get("user_id"),
            organization_id=lesson.get("organization_id"),
            available_time_minutes=lesson.get("available_time_minutes"),
            lesson_generation_count=lesson.get("lesson_generation_count"),
            steps=lesson.get("steps", []),
            topic=lesson.get("topic"),
            subject=lesson.get("subject"),
            grade=lesson.get("grade"),
            curriculum=lesson.get("curriculum"),
            difficulty=None,
            blocks=lesson.get("blocks", []),
            metadata=lesson.get("metadata", {}),
            program=lesson.get("program"),
            learning_objective=lesson.get("learning_objective"),
            generated_at=datetime.utcnow(),
            scaffolds=lesson.get("scaffolds", []),
            scaffold_resources=lesson.get("scaffold_resources", []),
            lesson_title=lesson.get("lesson_title"),
            lesson_no=lesson.get("lesson_no"),
            pd_resources=lesson.get("pd_resources", {}),
            keywords=lesson.get("keywords", []),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error retrieving lesson by ID", extra={"lesson_id": lesson_id, "error": str(e)})
        raise HTTPException(status_code=500, detail="Failed to retrieve lesson")



@router.delete("/{lesson_id}")
async def delete_lesson(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        lesson = await storage_service.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")
        if lesson.user_id != current_user:
            raise HTTPException(status_code=403, detail="Access denied")
        await storage_service.delete_lesson(lesson_id)
        return {"message": "Lesson deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error deleting lesson", extra={"lesson_id": lesson_id, "error": str(e)})
        raise HTTPException(status_code=500, detail="Failed to delete lesson")
