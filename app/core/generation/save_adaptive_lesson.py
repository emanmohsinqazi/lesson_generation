from typing import Optional, List
from app.models.requests import LessonRequest
from app.models.responses import LessonMetadata, LessonBlock
from app.models.lesson import Lesson
from app.services.storage_service import storage_service
from app.utils.logging import get_logger

logger = get_logger(__name__)


async def save_adaptive_lesson_plan(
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
    thinking_lens: Optional[str] = None,
    youtube_links: Optional[List[dict]] = None,  
):
    """Save lesson plan to storage with proper data cleaning"""
    for i, step in enumerate(steps):
        step["step_order"] = i + 1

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

    pd_resources = pd_resources or []
    pd_resources_pdfs = pd_resources_pdfs or []
    pd_resources_with_scores = pd_resources_with_scores or []
    pd_resources_pdfs_with_scores = pd_resources_pdfs_with_scores or []
    badge_objectives = badge_objectives or []
    youtube_links = youtube_links or []   

    safe_keywords = []
    if keywords:
        for kw in keywords:
            word = kw.get("word") or ""
            definition = kw.get("definition") or ""
            part_of_speech = kw.get("part_of_speech") or ""
            safe_keywords.append(
                {"word": word, "definition": definition, "part_of_speech": part_of_speech}
            )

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
        thinking_lens=thinking_lens,
        youtube_links=youtube_links,   
    )

    await storage_service.save_lesson(lesson)
    logger.info(
        f"Saved lesson {lesson_title} with {len(safe_keywords)} keywords "
        f"and {len(youtube_links)} YouTube videos"
    )
