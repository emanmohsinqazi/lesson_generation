# from fastapi import APIRouter, Depends, HTTPException 
# from typing import Optional, List
# from uuid import uuid4
# import json
# import random
# from datetime import datetime
# from app.models.requests import LessonRequest
# from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
# from app.dependencies import get_current_user
# from app.utils.logging import get_logger
# from app.core.generation.lesson_generator import generate_lesson_plan
# from app.core.generation.transformer import transform_llm_output_to_lesson_response
# from app.services.storage_service import storage_service
# from app.models.lesson import Lesson
# from app.core.generation.manual_call import generate_manual_lesson_plan
# from app.core.generation.get_resources_url import get_pd_resource_url, get_pd_resource_url_with_learning_objective
# from app.core.generation.learning_objective_generator import generate_learning_objective
# from openai import OpenAI
# router = APIRouter(prefix="/lessons", tags=["lessons"])
# logger = get_logger(__name__)

# async def _save_adaptive_lesson_plan(
#     lesson_id: str,
#     request,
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
#     keywords: Optional[List[dict]] = None
# ):
#     """Save lesson plan to storage with proper data cleaning and step_id consistency"""

#   #  Ensure every step gets a unique step_id (always generated in app)
#     for i, step in enumerate(steps):
#         step["step_id"] = step.get("step_id") or str(uuid4())
#         step["step_order"] = i + 1

#         # Normalize teacher_instructions to list[str]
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

#     safe_keywords = []
#     if keywords:
#         for kw in keywords:
#             word = kw.get("word") or ""
#             definition = kw.get("definition") or ""
#             safe_keywords.append({"word": word, "definition": definition})

#     lesson = Lesson(
#         lesson_id=lesson_id,
#         user_id=user_id,
#         grade=request.grade,
#         subject=request.subject,
#         organization_id=request.organization_id,
#         curriculum=request.curriculum,
#         available_time_minutes=request.available_time_minutes,
#         program=request.program,
#         learning_objective=request.learning_objective,
#         topic=topic,
#         lesson_generation_count=lesson_count,
#         steps=steps,
#         lesson_title=lesson_title,
#         lesson_no=lesson_no,
#         pd_resources=pd_resources,
#         pd_resources_pdfs=pd_resources_pdfs,
#         pd_resources_with_scores=pd_resources_with_scores,
#         pd_resources_pdfs_with_scores=pd_resources_pdfs_with_scores,
#         keywords=safe_keywords
#     )

#     await storage_service.save_lesson(lesson)
#     logger.info(f"Saved lesson {lesson_title} with {len(safe_keywords)} keywords and step_ids assigned")
# from app.config import settings
# client = OpenAI(api_key=settings.openai_api_key)
# from fastapi.concurrency import run_in_threadpool

# # --- Keyword definition functions ---
# def _get_keyword_definition_sync(keyword: str) -> str:
#     """
#     Synchronous helper to generate keyword definition using OpenAI Chat API.
#     """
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

#         # Clean markdown formatting if present
#         if content.startswith("```json"):
#             content = content[7:].strip("`").strip()
#         elif content.startswith("```"):
#             content = content.strip("`").strip()

#         return content

#     except Exception as e:
#         logger.warning(f"Keyword definition generation failed for '{keyword}': {e}")
#         return f"Definition of {keyword}"


# async def get_keyword_definition(keyword: str) -> str:
#     """
#     Async wrapper to run the synchronous OpenAI call in a threadpool.
#     """
#     return await run_in_threadpool(_get_keyword_definition_sync, keyword)


# # --- Route ---
# @router.post("/generatePlan", response_model=List[LessonResponse])
# async def generate_lesson_plan_route(
#     request: LessonRequest,
#     current_user: str = Depends(get_current_user)
# ):
#     """Generate lesson plan(s) with learning objective-based resource retrieval"""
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

#     # Shared resources for learning_objective
#     all_pd_resources_shared = set()
#     all_pd_resources_pdfs_shared = set()
#     all_pd_resources_with_scores_shared = []
#     all_pd_resources_pdfs_with_scores_shared = []

#     if request.learning_objective:
#         try:
#             shared_resource_urls = get_pd_resource_url_with_learning_objective(learning_objective=request.learning_objective)
#             all_pd_resources_shared.update(shared_resource_urls.get("pd_resources", []))
#             all_pd_resources_pdfs_shared.update(shared_resource_urls.get("pd_resources_pdfs", []))
#             all_pd_resources_with_scores_shared.extend(shared_resource_urls.get("pd_resources_with_scores", []))
#             all_pd_resources_pdfs_with_scores_shared.extend(shared_resource_urls.get("pd_resources_pdfs_with_scores", []))
#         except Exception as e:
#             logger.warning(
#                 "PD resource retrieval failed with provided learning objective", 
#                 extra={"learning_objective": request.learning_objective, "error": str(e)}
#             )

#     for lesson_no in range(1, request.lesson_generation_count + 1):
#         lesson_id = str(uuid4())
#         topic = request.topic.strip()

#         # Determine difficulty
#         if request.complexity_mode == "automatic":
#             difficulty = 0.5
#         elif request.complexity_mode == "manual":
#             avg_difficulty = sum(request.step_difficulties) / len(request.step_difficulties) if request.step_difficulties else 0.5
#             difficulty = avg_difficulty
#         else:
#             difficulty = request.difficulty if request.difficulty is not None else 0.5

#         # Generate lesson content
#         if request.complexity_mode == "manual":
#             result = await generate_manual_lesson_plan(
#                 topic=topic,
#                 subject=request.subject,
#                 grade=request.grade,
#                 step_difficulties=request.step_difficulties,
#                 step_count=request.step_count,
#                 available_time_minutes=request.available_time_minutes,
#                 curriculum=request.curriculum,
#                 preferred_blocks=request.preferred_blocks,
#                 program=request.program,
#                 learning_objective=request.learning_objective
#             )
#             step_difficulties = request.step_difficulties
#             avg_difficulty = sum(step_difficulties) / len(step_difficulties) if step_difficulties else 0.5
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
#             step_difficulties = [difficulty] * request.step_count
#             avg_difficulty = difficulty

#         if not result:
#             raise HTTPException(status_code=500, detail="Failed to generate lesson plan")

#         # Transform result
#         result = transform_llm_output_to_lesson_response(result, {
#             **request.dict(),
#             "difficulty": avg_difficulty,
#             "step_difficulties": step_difficulties
#         })

#         lesson_title = result.get("lesson_title", f"Lesson on {topic}")

#         # Normalize and generate definitions for keywords
#         keywords_list = []
#         for kw in result.get("keywords", []):
#             word = kw.get("word") if isinstance(kw, dict) else kw
#             definition = kw.get("definition") if isinstance(kw, dict) and kw.get("definition") else ""
#             if not definition:
#                 definition = await get_keyword_definition(word)
#             keywords_list.append({"word": word, "definition": definition})

#         # Assign step_ids here too, in case generator didn’t
#         for step in result.get("steps", []):
#             step["step_id"] = step.get("step_id") or str(uuid4())
#             step.pop("keywords", None)
#             step.pop("student_instructions", None)

#         # Initialize lesson-specific resources
#         all_pd_resources = set(all_pd_resources_shared)
#         all_pd_resources_pdfs = set(all_pd_resources_pdfs_shared)
#         all_pd_resources_with_scores = list(all_pd_resources_with_scores_shared)
#         all_pd_resources_pdfs_with_scores = list(all_pd_resources_pdfs_with_scores_shared)

#         # Learning objective
#         current_learning_objective = request.learning_objective
#         if not current_learning_objective:
#             current_learning_objective = generate_learning_objective(
#                 lesson_title=lesson_title,
#                 topic=topic,
#                 subject=request.subject,
#                 grade=request.grade,
#                 curriculum=request.curriculum
#             )
#             try:
#                 resource_urls = get_pd_resource_url_with_learning_objective(learning_objective=current_learning_objective)
#                 all_pd_resources.update(resource_urls.get("pd_resources", []))
#                 all_pd_resources_pdfs.update(resource_urls.get("pd_resources_pdfs", []))
#                 all_pd_resources_with_scores.extend(resource_urls.get("pd_resources_with_scores", []))
#                 all_pd_resources_pdfs_with_scores.extend(resource_urls.get("pd_resources_pdfs_with_scores", []))
#             except Exception as e:
#                 logger.warning(
#                     "PD resource retrieval failed with generated learning objective", 
#                     extra={"learning_objective": current_learning_objective, "error": str(e)}
#                 )

#         # Convert sets to lists
#         pd_resources_list = list(all_pd_resources)
#         pd_resources_pdfs_list = list(all_pd_resources_pdfs)

#         # Save lesson
#         await _save_adaptive_lesson_plan(
#             lesson_id=lesson_id,
#             request=request,
#             blocks=result["blocks"],
#             metadata=result["metadata"],
#             user_id=str(current_user),
#             steps=result.get("steps", []),
#             topic=topic,
#             lesson_count=request.lesson_generation_count,
#             lesson_title=lesson_title,
#             lesson_no=lesson_no,
#             pd_resources=pd_resources_list,
#             pd_resources_pdfs=pd_resources_pdfs_list,
#             pd_resources_with_scores=all_pd_resources_with_scores,
#             pd_resources_pdfs_with_scores=all_pd_resources_pdfs_with_scores,
#             keywords=keywords_list
#         )

#         # Create response
#         response_item = LessonResponse(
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
#             difficulty=avg_difficulty,
#             blocks=result["blocks"],
#             metadata=result["metadata"],
#             program=request.program,
#             learning_objective=current_learning_objective,
#             generated_at=datetime.utcnow(),
#             scaffolds=result.get("scaffolds", []),
#             scaffold_resources=result.get("scaffold_resources", []),
#             lesson_title=lesson_title,
#             lesson_no=lesson_no,
#             pd_resources=pd_resources_list,
#             pd_resources_pdfs=pd_resources_pdfs_list,
#             pd_resources_with_scores=all_pd_resources_with_scores,
#             pd_resources_pdfs_with_scores=all_pd_resources_pdfs_with_scores,
#             keywords=keywords_list
#         )

#         responses.append(response_item)

#     logger.info(f"Generated {len(responses)} lesson(s) for topic '{topic}' with learning objective functionality")
#     return responses


# @router.get("/all", response_model=List[LessonResponse])
# async def get_all_lessons_for_user(
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     """Get all lessons for the current user"""
#     try:
#         lessons = await storage_service.get_user_lessons(current_user)
#         return [
#             LessonResponse(
#                 lesson_id=lesson.lesson_id,
#                 topic=lesson.topic,
#                 subject=lesson.subject,
#                 grade=lesson.grade,
#                 curriculum=lesson.curriculum,
#                 difficulty=None,
#                 blocks=[],
#                 metadata={},
#                 program=lesson.program,
#                 learning_objective=lesson.learning_objective,
#                 lesson_title=lesson.lesson_title,
#                 lesson_no=lesson.lesson_no,
#                 pd_resources=lesson.pd_resources,
#                 pd_resources_pdfs=lesson.pd_resources_pdfs,
#                 keywords=getattr(lesson, "keywords", []) or []
#             )
#             for lesson in lessons
#         ]
#     except Exception as e:
#         logger.error("Error retrieving lessons", extra={"error": str(e)})
#         raise HTTPException(status_code=500, detail="Failed to retrieve lessons")


# @router.get("/{lesson_id}", response_model=LessonResponse)
# async def get_lesson_by_id(
#     lesson_id: str,
#     current_user: Optional[str] = Depends(get_current_user)
# ):
#     """Get a specific lesson by ID"""
#     try:
#         lesson = await storage_service.get_lesson_by_id(lesson_id)
#         if not lesson:
#             raise HTTPException(status_code=404, detail="Lesson not found")
        
#         # Check if user owns the lesson
#         if lesson.user_id != current_user:
#             raise HTTPException(status_code=403, detail="Access denied")
        
#         return LessonResponse(
#             lesson_id=lesson.lesson_id,
#             user_id=lesson.user_id,
#             organization_id=lesson.organization_id,
#             available_time_minutes=lesson.available_time_minutes,
#             lesson_generation_count=lesson.lesson_generation_count,
#             steps=lesson.steps or [],
#             topic=lesson.topic,
#             subject=lesson.subject,
#             grade=lesson.grade,
#             curriculum=lesson.curriculum,
#             difficulty=None,
#             blocks=[],
#             metadata={},
#             program=lesson.program,
#             learning_objective=lesson.learning_objective,
#             generated_at=datetime.utcnow(),
#             scaffolds=[],
#             scaffold_resources=[],
#             lesson_title=lesson.lesson_title,
#             lesson_no=lesson.lesson_no,
#             pd_resources=lesson.pd_resources,
#             pd_resources_pdfs=lesson.pd_resources_pdfs,
#             keywords=getattr(lesson, "keywords", []) or []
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
#     """Delete a lesson by ID"""
#     try:
#         lesson = await storage_service.get_lesson_by_id(lesson_id)
#         if not lesson:
#             raise HTTPException(status_code=404, detail="Lesson not found")
        
#         # Check if user owns the lesson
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
from app.core.generation.get_resources_url import get_pd_resource_url, get_pd_resource_url_with_learning_objective
from app.core.generation.learning_objective_generator import generate_learning_objective
from openai import OpenAI
from app.models.responses import PDResources
router = APIRouter(prefix="/lessons", tags=["lessons"])
logger = get_logger(__name__)

async def _save_adaptive_lesson_plan(
    lesson_id: str,
    request,
    blocks: List[LessonBlock],
    metadata: LessonMetadata,
    user_id: str,
    steps: List[dict],
    topic: str,
    lesson_count: int,
    lesson_title: str,
    lesson_no: int,
    pd_resources: Optional[dict] = None,
    keywords: Optional[List[dict]] = None
):
    """Save lesson plan to storage with proper data cleaning and step_id consistency"""

    
    for i, step in enumerate(steps):
        step["step_id"] = step.get("step_id") or str(uuid4())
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

    
    pd_resources = pd_resources or {
        "links": [],
        "pdfs": [],
        "links_with_scores": [],
        "pdfs_with_scores": []
    }

    safe_keywords = []
    if keywords:
        for kw in keywords:
            word = kw.get("word") or ""
            definition = kw.get("definition") or ""
            safe_keywords.append({"word": word, "definition": definition})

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
        keywords=safe_keywords
    )

    await storage_service.save_lesson(lesson)
    logger.info(f"Saved lesson {lesson_title} with {len(safe_keywords)} keywords and step_ids assigned")


from app.config import settings
client = OpenAI(api_key=settings.openai_api_key)
from fastapi.concurrency import run_in_threadpool


def _get_keyword_definition_sync(keyword: str) -> str:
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

# --- Route ---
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

    
    all_pd_resources_img = set()
    all_pd_resources_pdfs = set()
    all_pd_resources_img_with_scores = []
    all_pd_resources_pdfs_with_scores = []

    if request.learning_objective:
        try:
            shared_resource_urls = get_pd_resource_url_with_learning_objective(
                learning_objective=request.learning_objective
            )
            all_pd_resources_img.update(shared_resource_urls.get("pd_resources", []))
            all_pd_resources_pdfs.update(shared_resource_urls.get("pd_resources_pdfs", []))
            all_pd_resources_img_with_scores.extend(shared_resource_urls.get("pd_resources_with_scores", []))
            all_pd_resources_pdfs_with_scores.extend(shared_resource_urls.get("pd_resources_pdfs_with_scores", []))
        except Exception as e:
            logger.warning(
                "PD resource retrieval failed with provided learning objective",
                extra={"learning_objective": request.learning_objective, "error": str(e)}
            )

    for lesson_no in range(1, request.lesson_generation_count + 1):
        lesson_id = str(uuid4())
        topic = request.topic.strip()

        
        if request.complexity_mode == "automatic":
            difficulty = 0.5
            step_difficulties_for_lesson = [difficulty] * request.step_count
        elif request.complexity_mode == "manual":
            
            if request.step_difficulties and len(request.step_difficulties) >= lesson_no:
                step_difficulties_for_lesson = request.step_difficulties[lesson_no - 1]
                difficulty = sum(step_difficulties_for_lesson) / len(step_difficulties_for_lesson)
            else:
                
                step_difficulties_for_lesson = [0.5] * request.step_count
                difficulty = 0.5
        else:
            difficulty = request.difficulty if request.difficulty is not None else 0.5
            step_difficulties_for_lesson = [difficulty] * request.step_count

       
        if request.complexity_mode == "manual":
            result = await generate_manual_lesson_plan(
                topic=topic,
                subject=request.subject,
                grade=request.grade,
                step_difficulties=step_difficulties_for_lesson,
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
            "step_difficulties": step_difficulties_for_lesson
        })

        lesson_title = result.get("lesson_title", f"Lesson on {topic}")

       
        keywords_list = []
        for kw in result.get("keywords", []):
            word = kw.get("word") if isinstance(kw, dict) else kw
            definition = kw.get("definition") if isinstance(kw, dict) and kw.get("definition") else ""
            if not definition:
                definition = await get_keyword_definition(word)
            keywords_list.append({"word": word, "definition": definition})

       
        for step in result.get("steps", []):
            step["step_id"] = step.get("step_id") or str(uuid4())
            step.pop("keywords", None)
            step.pop("student_instructions", None)

        
        all_pd_resources_img_local = set(all_pd_resources_img)
        all_pd_resources_pdfs_local = set(all_pd_resources_pdfs)
        all_pd_resources_img_with_scores_local = list(all_pd_resources_img_with_scores)
        all_pd_resources_pdfs_with_scores_local = list(all_pd_resources_pdfs_with_scores)

        current_learning_objective = request.learning_objective
        if not current_learning_objective:
            current_learning_objective = generate_learning_objective(
                lesson_title=lesson_title,
                topic=topic,
                subject=request.subject,
                grade=request.grade,
                curriculum=request.curriculum
            )
            try:
                resource_urls = get_pd_resource_url_with_learning_objective(
                    learning_objective=current_learning_objective
                )
                all_pd_resources_img_local.update(resource_urls.get("pd_resources", []))
                all_pd_resources_pdfs_local.update(resource_urls.get("pd_resources_pdfs", []))
                all_pd_resources_img_with_scores_local.extend(resource_urls.get("pd_resources_with_scores", []))
                all_pd_resources_pdfs_with_scores_local.extend(resource_urls.get("pd_resources_with_scores", []))
            except Exception as e:
                logger.warning(
                    "PD resource retrieval failed with generated learning objective",
                    extra={"learning_objective": current_learning_objective, "error": str(e)}
                )

        pd_resources_obj = PDResources(
            links=list(all_pd_resources_img_local),
            pdfs=list(all_pd_resources_pdfs_local),
            links_with_scores=all_pd_resources_img_with_scores_local,
            pdfs_with_scores=all_pd_resources_pdfs_with_scores_local,
        )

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
            pd_resources=pd_resources_obj.dict(),
            keywords=keywords_list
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
            program=request.program,
            learning_objective=current_learning_objective,
            generated_at=datetime.utcnow(),
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_obj,
            keywords=keywords_list
        )
        responses.append(response_item)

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
        if lesson.user_id != current_user:
            raise HTTPException(status_code=403, detail="Access denied")
        return LessonResponse(
            lesson_id=lesson.lesson_id,
            user_id=lesson.user_id,
            organization_id=lesson.organization_id,
            available_time_minutes=lesson.available_time_minutes,
            lesson_generation_count=lesson.lesson_generation_count,
            steps=lesson.steps or [],
            topic=lesson.topic,
            subject=lesson.subject,
            grade=lesson.grade,
            curriculum=lesson.curriculum,
            difficulty=None,
            blocks=[],
            metadata={},
            program=lesson.program,
            learning_objective=lesson.learning_objective,
            generated_at=datetime.utcnow(),
            scaffolds=[],
            scaffold_resources=[],
            lesson_title=lesson.lesson_title,
            lesson_no=lesson.lesson_no,
            pd_resources=lesson.pd_resources,
            keywords=getattr(lesson, "keywords", []) or []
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
