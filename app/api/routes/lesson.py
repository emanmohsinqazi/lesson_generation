
# from fastapi import APIRouter, Depends, HTTPException
# from typing import Optional, List
# from uuid import uuid4
# import json
# from datetime import datetime
# from app.models.requests import LessonRequest
# from app.models.responses import LessonResponse, LessonMetadata, LessonBlock, PDResources
# from app.dependencies import get_current_user
# from app.utils.logging import get_logger
# from app.core.generation.lesson_generator import generate_lesson_plan
# from app.core.generation.transformer import transform_llm_output_to_lesson_response
# from app.services.storage_service import storage_service
# from app.models.lesson import Lesson, Step
# from app.core.generation.manual_call import generate_manual_lesson_plan
# from app.core.generation.get_resources_url import get_pd_resource_url_with_learning_objective
# from app.core.generation.learning_objective_generator import generate_learning_objective
# from openai import OpenAI
# from fastapi.concurrency import run_in_threadpool
# import os
# import uuid
# from fastapi.encoders import jsonable_encoder
# from app.core.generation.key_learning import generate_badge_objectives
# router = APIRouter(prefix="/lessons", tags=["lessons"])
# logger = get_logger(__name__)
# from app.config import settings
# client = OpenAI(api_key=settings.openai_api_key)

# image_desc_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\image_descriptions.json"
# pdf_desc_path = r"G:\fyp relevant\work\New folder\ai-lesson-generation\scripts\pdf_descriptions_short.json"

# with open(image_desc_path, "r", encoding="utf-8") as f:
#     image_descriptions = json.load(f)
# with open(pdf_desc_path, "r", encoding="utf-8") as f:
#     pdf_descriptions = json.load(f)

# image_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
#                    for item in image_descriptions}
# pdf_desc_dict = {item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
#                  for item in pdf_descriptions}

# async def _save_adaptive_lesson_plan(
#     lesson_id: str,
#     request: LessonRequest,
#     blocks: List[LessonBlock],
#     metadata: LessonMetadata,
#     user_id: str,
#     steps: List[dict],
#     topic: str,
#     lesson_count: int,
#     lesson_title: str,
#     lesson_no: int,
#     pd_resources: Optional[List[dict]] = None,
#     pd_resources_pdfs: Optional[List[dict]] = None,
#     pd_resources_with_scores: Optional[List[dict]] = None,
#     pd_resources_pdfs_with_scores: Optional[List[dict]] = None,
#     badge_objectives: Optional[List[dict]] = None,
#     learning_objective: Optional[str] = None ,
#     keywords: Optional[List[dict]] = None
# ):
#     """Save lesson plan to storage with proper data cleaning"""
#     for i, step in enumerate(steps):
#         step["step_order"] = i + 1
#         ti = step.get("teacher_instructions", [])
#         step["teacher_instructions"] = [
#             item["text"] if isinstance(item, dict) and "text" in item else str(item)
#             for item in ti
#         ] if isinstance(ti, list) else []
#         step.pop("student_instructions", None)
#         for skill in step.get("skills", []):
#             skill.pop("pd_resources", None)
#             skill.pop("pd_resources_pdfs", None)
#             skill.pop("pd_resources_score", None)
#             skill.pop("pd_resources_pdfs_score", None)
#             skill.pop("step_definitions", None)
    
#     pd_resources = pd_resources or []
#     pd_resources_pdfs = pd_resources_pdfs or []
#     pd_resources_with_scores = pd_resources_with_scores or []
#     pd_resources_pdfs_with_scores = pd_resources_pdfs_with_scores or []
#     badge_objectives = badge_objectives or []  
#     safe_keywords = []
#     if keywords:
#         for kw in keywords:
#             word = kw.get("word") or ""
#             definition = kw.get("definition") or ""
#             part_of_speech = kw.get("part_of_speech") or ""
#             safe_keywords.append({"word": word, "definition": definition, "part_of_speech": part_of_speech})
    
#     lesson = Lesson(
#         lesson_id=lesson_id,
#         user_id=user_id,
#         grade=request.grade,
#         subject=request.subject,
#         organization_id=request.organization_id,
#         curriculum=request.curriculum,
#         available_time_minutes=request.available_time_minutes,
#         program=request.program,
#         topic=topic,
#         lesson_generation_count=lesson_count,
#         steps=steps,
#         lesson_title=lesson_title,
#         learning_objective=learning_objective or request.learning_objective, 
#         lesson_no=lesson_no,
#         pd_resources=pd_resources,
#         pd_resources_pdfs=pd_resources_pdfs,
#         pd_resources_with_scores=pd_resources_with_scores,
#         pd_resources_pdfs_with_scores=pd_resources_pdfs_with_scores,
#         keywords=safe_keywords,
#         badge_objectives=badge_objectives
        
#     )

#     await storage_service.save_lesson(lesson)
#     logger.info(f"Saved lesson {lesson_title} with {len(safe_keywords)} keywords")



# def _get_keyword_definition_sync(keyword: str) -> str:
#     """Synchronous OpenAI call for keyword definition"""
#     prompt = f"Provide a concise and clear definition for the term: '{keyword}'."
#     try:
#         response = client.chat.completions.create(
#             model="gpt-4.1-mini",
#             messages=[
#                 {"role": "system", "content": "You are a lesson generator for manual flow."},
#                 {"role": "user", "content": prompt}
#             ],
#             temperature=0.3,
#             max_tokens=60
#         )
#         content = response.choices[0].message.content.strip()
#         if content.startswith("```json"):
#             content = content[7:].strip("`").strip()
#         elif content.startswith("```"):
#             content = content.strip("`").strip()
#         return content
#     except Exception as e:
#         logger.warning(f"Keyword definition generation failed for '{keyword}': {e}")
#         return f"Definition of {keyword}"


# async def get_keyword_definition(keyword: str) -> str:
#     return await run_in_threadpool(_get_keyword_definition_sync, keyword)
# def _get_keyword_pos_sync(keyword: str) -> str:
#     """
#     Synchronous helper to classify part of speech (noun, verb, adjective, etc.)
#     """
#     prompt = f"Identify the main part of speech of the word: '{keyword}'. Answer with only one word like 'noun', 'verb', 'adjective', etc."
#     try:
#         response = client.chat.completions.create(
#             model="gpt-4.1-mini",
#             messages=[
#                 {"role": "system", "content": "You are a precise linguistic classifier."},
#                 {"role": "user", "content": prompt}
#             ],
#             temperature=0,
#             max_tokens=10
#         )
#         content = response.choices[0].message.content.strip().lower()
#         return content
#     except Exception as e:
#         logger.warning(f"POS classification failed for '{keyword}': {e}")
#         return "unknown"
# async def get_keyword_pos(keyword: str) -> str:
#     return await run_in_threadpool(_get_keyword_pos_sync, keyword)

# @router.post("/generatePlan", response_model=List[LessonResponse])
# async def generate_lesson_plan_route(
#     request: LessonRequest,
#     current_user: str = Depends(get_current_user)
# ):
#     if not current_user:
#         raise HTTPException(status_code=401, detail="Authentication failed or token is missing")
#     if not request.program:
#         raise HTTPException(status_code=400, detail="'program' is required.")

    
#     existing_lesson = await storage_service.get_lesson_by_user_and_topic(
#         user_id=str(current_user),
#         topic=request.topic.strip().lower()
#     )
#     if existing_lesson:
#         raise HTTPException(
#             status_code=400,
#             detail=f"You've already generated lessons on '{request.topic.strip()}'. Please choose a new topic."
#         )

#     if request.lesson_generation_count > 5:
#         raise HTTPException(status_code=400, detail="Maximum allowed lessons is 5")
#     if request.step_count > 6:
#         raise HTTPException(status_code=400, detail="Maximum allowed steps is 6")
#     if request.complexity_mode == "automatic" and request.difficulty not in (None, 0.5):
#         raise HTTPException(
#             status_code=400,
#             detail="Do not set 'difficulty' manually when complexity_mode is 'automatic'."
#         )

#     responses = []

    
#     all_pd_resources_img_with_scores = []
#     all_pd_resources_pdfs_with_scores = []

    
#     if request.learning_objective:
#         try:
#             shared_resource_urls = get_pd_resource_url_with_learning_objective(
#                 learning_objective=request.learning_objective
#             )
#             all_pd_resources_img_with_scores.extend(shared_resource_urls.get("pd_resources_with_scores", []))
#             all_pd_resources_pdfs_with_scores.extend(shared_resource_urls.get("pd_resources_pdfs_with_scores", []))
#         except Exception as e:
#             logger.warning("PD resource fetch failed with provided objective", extra={"error": str(e)})


#     for lesson_no in range(1, request.lesson_generation_count + 1):
#         lesson_id = str(uuid4())
#         topic = request.topic.strip()
#         difficulty = 0.5 if request.complexity_mode == "automatic" else request.difficulty or 0.5
#         step_difficulties = [difficulty] * request.step_count
#         if request.complexity_mode == "manual":
#             result = await generate_manual_lesson_plan(
#                 topic=topic,
#                 subject=request.subject,
#                 grade=request.grade,
#                 step_difficulties=step_difficulties,
#                 step_count=request.step_count,
#                 available_time_minutes=request.available_time_minutes,
#                 curriculum=request.curriculum,
#                 preferred_blocks=request.preferred_blocks,
#                 program=request.program,
#                 learning_objective=request.learning_objective
#             )
#         else:
#             result = await generate_lesson_plan(
#                 topic=topic,
#                 subject=request.subject,
#                 grade=request.grade,
#                 difficulty=difficulty,
#                 step_count=request.step_count,
#                 available_time_minutes=request.available_time_minutes,
#                 curriculum=request.curriculum,
#                 preferred_blocks=request.preferred_blocks,
#                 program=request.program,
#                 learning_objective=request.learning_objective
#             )

#         if not result:
#             raise HTTPException(status_code=500, detail="Failed to generate lesson plan")

#         result = transform_llm_output_to_lesson_response(result, {
#             **request.dict(),
#             "difficulty": difficulty,
#             "step_difficulties": step_difficulties
#         })

#         lesson_title = result.get("lesson_title", f"Lesson on {topic}")
#         current_learning_objective = request.learning_objective or result.get("learning_objective")
#         if not current_learning_objective:
#             try:
#                 current_learning_objective = generate_learning_objective(
#                     lesson_title=lesson_title,
#                     topic=topic,
#                     subject=request.subject,
#                     grade=request.grade,
#                     curriculum=request.curriculum
#                 )
#                 resource_urls = get_pd_resource_url_with_learning_objective(
#                     learning_objective=current_learning_objective
#                 )
#                 all_pd_resources_img_with_scores.extend(resource_urls.get("pd_resources_with_scores", []))
#                 all_pd_resources_pdfs_with_scores.extend(resource_urls.get("pd_resources_pdfs_with_scores", []))
#             except Exception as e:
#                 logger.warning("Objective/PD fetch failed", extra={"error": str(e)})
#                 current_learning_objective = ""

#         # --- enrich keywords with definitions + part of speech ---
#         keywords_list = []
#         for kw in result.get("keywords", []):
#             word = kw.get("word") if isinstance(kw, dict) else kw
#             definition = kw.get("definition") if isinstance(kw, dict) and kw.get("definition") else ""
#             if not definition:
#                 definition = await get_keyword_definition(word)
#             pos = await get_keyword_pos(word)
#             keywords_list.append({
#                 "word": word,
#                 "definition": definition,
#                 "part_of_speech": pos
#             })
        
#         pdf_resource = all_pd_resources_pdfs_with_scores[0] if all_pd_resources_pdfs_with_scores else {}
#         img_resource = all_pd_resources_img_with_scores[0] if all_pd_resources_img_with_scores else {}

#         pd_resources_obj = {
#             "pd_resource_pdf_url": pdf_resource.get("url"),
#             "pd_resource_pdf_score": pdf_resource.get("score"),
#             "pd_resource_pdf_file_name": os.path.basename(pdf_resource["url"]) if pdf_resource.get("url") else None,
#             "pd_resource_pdf_description": pdf_desc_dict.get(os.path.basename(pdf_resource["url"]), "") if pdf_resource.get("url") else None,
#             "pd_resource_img_url": img_resource.get("url"),
#             "pd_resource_img_score": img_resource.get("score"),
#             "pd_resource_img_file_name": os.path.basename(img_resource["url"]) if img_resource.get("url") else None,
#             "pd_resource_img_description": image_desc_dict.get(os.path.basename(img_resource["url"]), "") if img_resource.get("url") else None
#         }

#         badge_objectives = generate_badge_objectives(topic=topic,subject=request.subject,grade=request.grade)
#         await _save_adaptive_lesson_plan(
#             lesson_id=lesson_id,
#             request=request,
#             blocks=result.get("blocks", []),
#             metadata=result.get("metadata", {}),
#             user_id=str(current_user),
#             steps=result.get("steps", []),
#             topic=topic,
#             lesson_count=request.lesson_generation_count,
#             lesson_title=lesson_title,
#             lesson_no=lesson_no,
#             pd_resources=pd_resources_obj,
#             badge_objectives=badge_objectives,
#             #learning_objective=current_learning_objective,
#             keywords=keywords_list 
#         )
#         responses.append(LessonResponse(
#             lesson_id=lesson_id,
#             user_id=str(current_user),
#             organization_id=request.organization_id,
#             available_time_minutes=request.available_time_minutes,
#             lesson_generation_count=request.lesson_generation_count,
#             steps=result.get("steps", []),
#             topic=topic,
#             subject=request.subject,
#             grade=request.grade,
#             curriculum=request.curriculum,
#             difficulty=difficulty,
#             blocks=result.get("blocks", []),
#             metadata=result.get("metadata", {}),
#             program=request.program,
#             learning_objective=current_learning_objective,
#             generated_at=datetime.utcnow(),
#             scaffolds=result.get("scaffolds", []),
#             scaffold_resources=result.get("scaffold_resources", []),
#             lesson_title=lesson_title,
#             lesson_no=lesson_no,
#             pd_resources=pd_resources_obj,
#             keywords=keywords_list,
#             badge_objectives=badge_objectives 
#         ))

#     return responses


# @router.get("/{lesson_id}", response_model=LessonResponse)
# async def get_lesson_by_id(
#     lesson_id: str,
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     try:
#         lesson = await storage_service.get_lesson_by_id(lesson_id)
#         if not lesson:
#             raise HTTPException(status_code=404, detail="Lesson not found")

#         # dict-style access
#         if lesson.get("user_id") != current_user:
#             raise HTTPException(status_code=403, detail="Access denied")

#         return LessonResponse(
#             lesson_id=lesson.get("lesson_id"),
#             user_id=lesson.get("user_id"),
#             organization_id=lesson.get("organization_id"),
#             available_time_minutes=lesson.get("available_time_minutes"),
#             lesson_generation_count=lesson.get("lesson_generation_count"),
#             steps=lesson.get("steps", []),
#             topic=lesson.get("topic"),
#             subject=lesson.get("subject"),
#             grade=lesson.get("grade"),
#             curriculum=lesson.get("curriculum"),
#             difficulty=None,
#             blocks=lesson.get("blocks", []),
#             metadata=lesson.get("metadata", {}),
#             program=lesson.get("program"),
#             learning_objective=lesson.get("learning_objective"),
#             generated_at=datetime.utcnow(),
#             scaffolds=lesson.get("scaffolds", []),
#             scaffold_resources=lesson.get("scaffold_resources", []),
#             lesson_title=lesson.get("lesson_title"),
#             lesson_no=lesson.get("lesson_no"),
#             pd_resources=lesson.get("pd_resources", {}),
#             keywords=lesson.get("keywords", []),
#         )
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error("Error retrieving lesson by ID", extra={"lesson_id": lesson_id, "error": str(e)})
#         raise HTTPException(status_code=500, detail="Failed to retrieve lesson")



# @router.delete("/{lesson_id}")
# async def delete_lesson(
#     lesson_id: str,
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     try:
#         lesson = await storage_service.get_lesson_by_id(lesson_id)
#         if not lesson:
#             raise HTTPException(status_code=404, detail="Lesson not found")
#         if lesson.user_id != current_user:
#             raise HTTPException(status_code=403, detail="Access denied")
#         await storage_service.delete_lesson(lesson_id)
#         return {"message": "Lesson deleted successfully"}
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error("Error deleting lesson", extra={"lesson_id": lesson_id, "error": str(e)})
#         raise HTTPException(status_code=500, detail="Failed to delete lesson")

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
from app.core.generation.key_learning import generate_badge_objectives
from app.core.generation.thinking_lens_generator import generate_thinking_lens
router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)
from app.config import settings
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

# Updated sections of the lesson route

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
    badge_objectives: Optional[List[dict]] = None,
    learning_objective: Optional[str] = None,
    keywords: Optional[List[dict]] = None,
    thinking_lens: Optional[str] = None
):
    """Save lesson plan to storage with proper data cleaning"""
    for i, step in enumerate(steps):
        step["step_order"] = i + 1
        
        # Ensure step_objective is always present
        if "step_objective" not in step or not step["step_objective"]:
            step["step_objective"] = f"Complete step {i + 1} of the lesson"
        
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
    
    # Rest of the function remains the same...
    pd_resources = pd_resources or []
    pd_resources_pdfs = pd_resources_pdfs or []
    pd_resources_with_scores = pd_resources_with_scores or []
    pd_resources_pdfs_with_scores = pd_resources_pdfs_with_scores or []
    badge_objectives = badge_objectives or []  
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
        topic=topic,
        lesson_generation_count=lesson_count,
        steps=steps,
        lesson_title=lesson_title,
        learning_objective=learning_objective or request.learning_objective, 
        lesson_no=lesson_no,
        pd_resources=pd_resources,
        pd_resources_pdfs=pd_resources_pdfs,
        pd_resources_with_scores=pd_resources_with_scores,
        pd_resources_pdfs_with_scores=pd_resources_pdfs_with_scores,
        keywords=safe_keywords,
        badge_objectives=badge_objectives,
        thinking_lens=thinking_lens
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
def _get_keyword_pos_sync(keyword: str, context: str = "") -> str:
    """
    Synchronous helper to classify part of speech with improved accuracy
    """
    # Create a more comprehensive prompt with context and examples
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
            temperature=0.1,  # Lower temperature for more consistent results
            max_tokens=20  # Increased token limit
        )
        
        content = response.choices[0].message.content.strip().lower()
        
        # Clean up the response to extract just the part of speech
        valid_pos = ["noun", "verb", "adjective", "adverb", "preposition", "conjunction", "pronoun"]
        
        # Check if response contains a valid POS
        for pos in valid_pos:
            if pos in content:
                return pos
        
        # Fallback: try to extract from common response patterns
        if "noun" in content or "thing" in content or "concept" in content:
            return "noun"
        elif "verb" in content or "action" in content:
            return "verb"
        elif "adjective" in content or "descriptive" in content:
            return "adjective"
        elif "adverb" in content:
            return "adverb"
        
        # If all else fails, return noun as default
        logger.warning(f"Could not determine POS for '{keyword}', response was: '{content}'")
        return "noun"
        
    except Exception as e:
        logger.warning(f"POS classification failed for '{keyword}': {e}")
        return "noun"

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

    # Shared PD resources if learning objective is provided
    if request.learning_objective:
        try:
            shared_resource_urls = get_pd_resource_url_with_learning_objective(
                learning_objective=request.learning_objective
            )
            all_pd_resources_img_with_scores.extend(shared_resource_urls.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(shared_resource_urls.get("pd_resources_pdfs_with_scores", []))
        except Exception as e:
            logger.warning("PD resource fetch failed with provided objective", extra={"error": str(e)})

    # Track used keywords across all lessons to ensure uniqueness
    used_keywords = set()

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
              
        # --- Generate lesson-specific keywords ---
        import random

        keyword_count = random.randint(8, 12)
        lesson_specific_keywords = await generate_lesson_specific_keywords(
            lesson_content=result,
            lesson_no=lesson_no,
            lesson_title=lesson_title,
            topic=topic,
            subject=request.subject,
            grade=request.grade,
            used_keywords=used_keywords,
            max_keywords=keyword_count
        )
        
        # Update used_keywords set
        for kw in lesson_specific_keywords:
            used_keywords.add(kw["word"].lower())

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
        thinking_lens = generate_thinking_lens(
               lesson_title=lesson_title,
               topic=topic,
               subject=request.subject,
               grade=request.grade  )
        badge_objectives = generate_badge_objectives(topic=topic, subject=request.subject, grade=request.grade)
        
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
            badge_objectives=badge_objectives,
            learning_objective=current_learning_objective,
            keywords=lesson_specific_keywords,
            thinking_lens=thinking_lens  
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
            keywords=lesson_specific_keywords,  
            badge_objectives=badge_objectives,
            thinking_lens=thinking_lens
        ))

    return responses



async def generate_lesson_specific_keywords(
    lesson_content: dict,
    lesson_no: int,
    lesson_title: str,
    topic: str,
    subject: str,
    grade: str,
    used_keywords: set,
    max_keywords: int = 10  # Changed default from 5 to 10
) -> List[dict]:
    """
    Generate keywords specific to each lesson based on lesson content and number.
    Ensures keywords are unique across lessons in the same request.
    Now generates 8-12 keywords per lesson.
    """
    try:
        lesson_specific_content = extract_lesson_specific_content(lesson_content, lesson_no)
        
        exclusion_text = ""
        if used_keywords:
            exclusion_text = f"\nEXCLUDE these already used keywords: {', '.join(used_keywords)}"
        
        prompt = f"""
        Generate {max_keywords} unique, relevant keywords specifically for Lesson #{lesson_no}.
        Focus on terms that are particularly important for THIS specific lesson content.
        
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
        2. Keywords must be relevant to the specific lesson content above
        3. Keywords must be appropriate for {grade} grade {subject}
        4. Keywords must be different from any previously used keywords
        5. Include a mix of:
           - Core concept terms
           - Action/skill words
           - Descriptive terms
           - Subject-specific vocabulary
        6. Return only the keywords as a comma-separated list
        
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
        max_attempts = max_keywords * 2  # Allow for some retries if duplicates found
        
        for word in keyword_words:
            if attempts >= max_attempts:
                break
                
            word = word.strip()
            if word and word.lower() not in used_keywords and len(keywords_list) < max_keywords:
                definition = await get_keyword_definition(word)
                pos = await get_keyword_pos(word)
                keywords_list.append({
                    "word": word,
                    "definition": definition,
                    "part_of_speech": pos
                })
            else:
                logger.info(f"Skipping duplicate or invalid keyword: {word}")
            
            attempts += 1
        
        # If we didn't get enough keywords, generate additional ones
        if len(keywords_list) < 8:  # Minimum of 8 keywords
            additional_keywords = await generate_additional_keywords(
                topic=topic,
                subject=subject,
                grade=grade,
                existing_keywords=used_keywords.union({kw["word"].lower() for kw in keywords_list}),
                needed_count=8 - len(keywords_list)
            )
            keywords_list.extend(additional_keywords)
        
        logger.info(f"Generated {len(keywords_list)} unique keywords for lesson {lesson_no}")
        return keywords_list
        
    except Exception as e:
        logger.warning(f"Lesson-specific keyword generation failed for lesson {lesson_no}: {e}")
        # Return fallback keywords if generation fails
        return await generate_fallback_keywords(topic, subject, grade, max_keywords)

async def generate_additional_keywords(
    topic: str,
    subject: str,
    grade: str,
    existing_keywords: set,
    needed_count: int
) -> List[dict]:
    """Generate additional keywords when the initial generation doesn't produce enough"""
    
    exclusion_text = f"\nEXCLUDE these keywords: {', '.join(existing_keywords)}"
    
    prompt = f"""
    Generate {needed_count} additional educational keywords for:
    - Topic: {topic}
    - Subject: {subject}
    - Grade: {grade}
    {exclusion_text}
    
    Focus on:
    - Basic vocabulary terms
    - Learning action words
    - General subject concepts
    - Age-appropriate terminology
    
    Return only keywords as a comma-separated list.
    """
    
    try:
        response = await run_in_threadpool(_generate_keywords_sync, prompt)
        keyword_words = [kw.strip() for kw in response.strip().split(",") if kw.strip()]
        
        additional_keywords = []
        for word in keyword_words:
            if word.lower() not in existing_keywords and len(additional_keywords) < needed_count:
                definition = await get_keyword_definition(word)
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


# Add fallback function for when keyword generation completely fails:

async def generate_fallback_keywords(
    topic: str,
    subject: str,
    grade: str,
    count: int
) -> List[dict]:
    """Generate basic fallback keywords when all else fails"""
    
    fallback_keywords = [
        "learning", "education", "knowledge", "understanding", "practice",
        "skill", "concept", "activity", "lesson", "study", "explore", "discover"
    ]
    
    keywords_list = []
    for i, word in enumerate(fallback_keywords[:count]):
        definition = await get_keyword_definition(word)
        pos = await get_keyword_pos(word)
        keywords_list.append({
            "word": word,
            "definition": definition,
            "part_of_speech": pos
        })
    
    return keywords_list


# Update the _generate_keywords_sync function to handle larger requests:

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
            max_tokens=200  # Increased from 100 to accommodate more keywords
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Keyword generation failed: {e}")
        return ""
def _generate_keywords_sync(prompt: str) -> str:
    """Synchronous OpenAI call for keyword generation"""
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a precise keyword generator for educational content. Generate only relevant, unique keywords."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=100
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Keyword generation failed: {e}")
        return ""


def extract_lesson_specific_content(lesson_content: dict, lesson_no: int) -> str:
    """
    Extract content specific to this lesson that can be used for keyword generation.
    This focuses on the unique aspects of each lesson.
    """
    content_parts = []
    
    # Add lesson title if available
    if lesson_content.get("lesson_title"):
        content_parts.append(f"Title: {lesson_content['lesson_title']}")
    
    # Add specific steps content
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
    
    # Add any lesson-specific metadata
    if lesson_content.get("metadata"):
        metadata = lesson_content["metadata"]
        if isinstance(metadata, dict):
            for key, value in metadata.items():
                if value and key not in ["lesson_id", "user_id", "generated_at"]:
                    content_parts.append(f"{key}: {value}")
    
    return "\n".join(content_parts)

@router.get("/{lesson_id}", response_model=LessonResponse)
async def get_lesson_by_id(
    lesson_id: str,
    current_user: Optional[str] = Depends(get_current_user)
):
    try:
        lesson = await storage_service.get_lesson_by_id(lesson_id)
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

        if lesson.get("user_id") != current_user:
            raise HTTPException(status_code=403, detail="Access denied")

        # Ensure all steps have step_objective
        steps = lesson.get("steps", [])
        for i, step in enumerate(steps):
            if "step_objective" not in step or not step["step_objective"]:
                step["step_objective"] = f"Complete step {i + 1} of the lesson"

        return LessonResponse(
            lesson_id=lesson.get("lesson_id"),
            user_id=lesson.get("user_id"),
            organization_id=lesson.get("organization_id"),
            available_time_minutes=lesson.get("available_time_minutes"),
            lesson_generation_count=lesson.get("lesson_generation_count"),
            steps=steps,  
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