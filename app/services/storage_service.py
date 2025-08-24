from typing import List, Optional, Union
from fastapi.concurrency import run_in_threadpool
from app.models.lesson import Lesson, Step, Skill, SkillMetadata, PDResources
from app.database.repositories.lesson_repo import LessonRepository
from app.database.supabase_client import supabase_client
from app.utils.logging import get_logger
from app.utils.exceptions import DatabaseError
import uuid

logger = get_logger(__name__)


class StorageService:
    """Service for managing lesson + step storage operations"""

    def __init__(self):
        self.lesson_repo = LessonRepository()

    # --- Fetch lesson by user and topic ---
    async def get_lesson_by_user_and_topic(self, user_id: str, topic: str) -> Optional[Lesson]:
        def _check_existing():
            response = (
                supabase_client.client
                .from_("lessons")
                .select("*")
                .eq("user_id", user_id)
                .eq("topic", topic)
                .limit(1)
                .execute()
            )
            return response.data

        existing = await run_in_threadpool(_check_existing)
        return Lesson(**existing[0]) if existing else None

    # --- Fetch lesson by lesson_id ---
    async def get_lesson_by_id(self, lesson_id: str) -> Optional[Lesson]:
        try:
            def _fetch():
                response = (
                    supabase_client.client
                    .from_("lessons")
                    .select("*")
                    .eq("lesson_id", lesson_id)
                    .limit(1)
                    .execute()
                )
                return response.data

            data = await run_in_threadpool(_fetch)
            return Lesson(**data[0]) if data else None
        except Exception as e:
            logger.error("Error fetching lesson by ID", extra={"error": str(e)})
            raise DatabaseError(f"Failed to fetch lesson by ID: {str(e)}")

    # --- Fetch single step by ID ---
    async def get_step_by_id(self, lesson_id: str, step_id: str) -> Optional[Step]:
        try:
            def _fetch():
                response = (
                    supabase_client.client
                    .from_("steps")
                    .select("*")
                    .eq("step_id", step_id)
                    .eq("lesson_id", lesson_id)
                    .limit(1)
                    .execute()
                )
                return response.data

            data = await run_in_threadpool(_fetch)
            return Step(**data[0]) if data else None
        except Exception as e:
            logger.error("Error fetching step by ID", extra={"error": str(e)})
            raise DatabaseError(f"Failed to fetch step by ID: {str(e)}")

    # --- Insert new step ---
    async def insert_step(self, step: Union[Step, dict]) -> str:
        try:
            if isinstance(step, dict):
                step = Step(**step)

            step_data = {
                "step_id": str(step.step_id),
                "lesson_id": str(step.lesson_id),
                "title": step.title,
                "description": step.description,
                "step_definition": step.step_definitions,
                "difficulty": step.difficulty,
                "type": step.type,
                "complexity_level": step.complexity_level,
                "complexity_level_description": step.complexity_level_description,
                "time_allocated_minutes": step.time_allocated_minutes,
                "time_rationale": step.time_rationale,
                "teacher_instructions": step.teacher_instructions or [],
                "step_order": step.step_order,
            }

            def _insert():
                response = supabase_client.client.from_("steps").insert(step_data).execute()
                return response.data

            await run_in_threadpool(_insert)

            # ✅ Save skills
            if step.skills:
                skill_rows = [
                    {
                        "skill_id": str(getattr(s, "skill_id", None) or uuid.uuid4()),
                        "lesson_id": str(step.lesson_id),
                        "step_id": str(step.step_id),
                        "name": s.name,
                        "color": s.color,
                        "category": s.category,
                        "icon_url": s.icon_url,
                    }
                    for s in step.skills
                ]
                supabase_client.client.from_("skills").upsert(skill_rows).execute()

            # ✅ Save skill metadata
            if step.skill_metadata:
                skill_meta_rows = [
                    {
                        "metadata_id": str(getattr(m, "metadata_id", None) or uuid.uuid4()),
                        "lesson_id": str(step.lesson_id),
                        "step_id": str(step.step_id),
                        "supporting_question": m.supporting_question,
                        "media": m.media,
                    }
                    for m in step.skill_metadata
                ]
                supabase_client.client.from_("skill_metadata").upsert(skill_meta_rows).execute()

            logger.info("Step inserted", extra={"step_id": str(step.step_id)})
            return str(step.step_id)
        except Exception as e:
            logger.error("Error inserting step", extra={"error": str(e)})
            raise DatabaseError(f"Failed to insert step: {str(e)}")

    # --- Save full lesson with steps ---
    async def save_lesson(self, lesson: Lesson) -> str:
        try:
            # ✅ Ensure pd_resources is always a PDResources object
            if isinstance(lesson.pd_resources, dict):
                pd = PDResources(**lesson.pd_resources)
            elif isinstance(lesson.pd_resources, PDResources):
                pd = lesson.pd_resources
            else:
                pd = PDResources()

            lesson_data = {
                "lesson_id": str(lesson.lesson_id),
                "user_id": str(lesson.user_id),
                "organization_id": str(lesson.organization_id) if lesson.organization_id else None,
                "grade": lesson.grade,
                "subject": lesson.subject,
                "curriculum": lesson.curriculum,
                "available_time_minutes": lesson.available_time_minutes,
                "program": lesson.program,
                "learning_objective": lesson.learning_objective,
                "topic": lesson.topic,
                "lesson_generation_count": lesson.lesson_generation_count,
                "lesson_title": lesson.lesson_title,
                "lesson_no": lesson.lesson_no,
                # ✅ Store whole PDResources as JSONB
                "pd_resources": {
                    "links": pd.links or [],
                    "pdfs": pd.pdfs or [],
                    "links_with_scores": pd.links_with_scores or [],
                    "pdfs_with_scores": pd.pdfs_with_scores or [],
                },
                "keywords": lesson.keywords or [],
            }

            supabase_client.client.from_("lessons").upsert(lesson_data).execute()

            # --- Save steps, skills, and skill metadata ---
            for raw_step in lesson.steps:
                step = Step(**raw_step) if isinstance(raw_step, dict) else raw_step
                if not getattr(step, "step_id", None):
                    raise DatabaseError("Step is missing step_id")

                step_data = {
                    "step_id": str(step.step_id),
                    "lesson_id": str(lesson.lesson_id),
                    "title": step.title,
                    "description": step.description,
                    "step_definition": step.step_definitions,
                    "difficulty": step.difficulty,
                    "type": step.type,
                    "complexity_level": step.complexity_level,
                    "complexity_level_description": step.complexity_level_description,
                    "time_allocated_minutes": step.time_allocated_minutes,
                    "time_rationale": step.time_rationale,
                    "teacher_instructions": step.teacher_instructions or [],
                    "step_order": step.step_order,
                }
                supabase_client.client.from_("steps").upsert(step_data).execute()

                # ✅ Save skills
                if step.skills:
                    skill_rows = []
                    for s in step.skills:
                        skill = Skill(**s) if isinstance(s, dict) else s
                        skill_rows.append(
                            {
                                "skill_id": str(skill.skill_id or uuid.uuid4()),
                                "lesson_id": str(lesson.lesson_id),
                                "step_id": str(step.step_id),
                                "name": skill.name,
                                "color": skill.color,
                                "category": skill.category,
                                "icon_url": skill.icon_url,
                            }
                        )
                    supabase_client.client.from_("skills").upsert(skill_rows).execute()

                # ✅ Save skill metadata
                if step.skill_metadata:
                    metadata_rows = []
                    for m in step.skill_metadata:
                        metadata = SkillMetadata(**m) if isinstance(m, dict) else m
                        metadata_rows.append(
                            {
                                "metadata_id": str(metadata.metadata_id or uuid.uuid4()),
                                "lesson_id": str(lesson.lesson_id),
                                "step_id": str(step.step_id),
                                "supporting_question": metadata.supporting_question,
                                "media": metadata.media,
                            }
                        )
                    supabase_client.client.from_("skill_metadata").upsert(metadata_rows).execute()

            return str(lesson.lesson_id)

        except Exception as e:
            logger.error("Error saving lesson", extra={"error": str(e)})
            raise DatabaseError(f"Failed to save lesson: {str(e)}")

    # --- Fetch lesson (wrapper for repo) ---
    async def get_lesson(self, lesson_id: str) -> Optional[Lesson]:
        try:
            return await self.lesson_repo.get_lesson(lesson_id)
        except Exception as e:
            logger.error(
                "Error retrieving lesson",
                extra={"error": str(e), "lesson_id": lesson_id},
            )
            raise DatabaseError(f"Failed to retrieve lesson: {str(e)}")

    # --- Fetch all lessons for a user ---
    async def get_user_lessons(self, user_id: str, limit: int = 50) -> List[Lesson]:
        try:
            def _fetch_lessons():
                response = (
                    supabase_client.client.from_("lessons")
                    .select("*")
                    .eq("user_id", user_id)
                    .limit(limit)
                    .execute()
                )
                return response.data

            lessons_raw = await run_in_threadpool(_fetch_lessons)
            lessons = [Lesson(**lesson) for lesson in lessons_raw] if lessons_raw else []
            logger.info(
                "User lessons retrieved",
                extra={"user_id": user_id, "count": len(lessons)},
            )
            return lessons
        except Exception as e:
            logger.error(
                "Error retrieving user lessons",
                extra={"error": str(e), "user_id": user_id},
            )
            raise DatabaseError(f"Failed to retrieve user lessons: {str(e)}")

    # --- Update lesson ---
    async def update_lesson(self, lesson_id: str, user_id: str, updates: dict) -> bool:
        try:
            lesson = await self.get_lesson(lesson_id)
            if not lesson or str(lesson.user_id) != str(user_id):
                logger.warning(
                    "Unauthorized lesson update attempt",
                    extra={"lesson_id": lesson_id, "user_id": user_id},
                )
                return False

            success = await self.lesson_repo.update_lesson(lesson_id, updates)
            if success:
                logger.info(
                    "Lesson updated successfully", extra={"lesson_id": lesson_id}
                )
            return success
        except Exception as e:
            logger.error(
                "Error updating lesson",
                extra={"error": str(e), "lesson_id": lesson_id},
            )
            raise DatabaseError(f"Failed to update lesson: {str(e)}")

    # --- Delete lesson ---
    async def delete_lesson(self, lesson_id: str, user_id: str) -> bool:
        try:
            success = await self.lesson_repo.delete_lesson(lesson_id, user_id)
            if success:
                logger.info(
                    "Lesson deleted successfully", extra={"lesson_id": lesson_id}
                )
            else:
                logger.warning(
                    "Lesson deletion failed",
                    extra={"lesson_id": lesson_id, "user_id": user_id},
                )
            return success
        except Exception as e:
            logger.error(
                "Error deleting lesson",
                extra={"error": str(e), "lesson_id": lesson_id},
            )
            raise DatabaseError(f"Failed to delete lesson: {str(e)}")
    # --- Update existing step with skills and metadata ---
    async def update_step(self, lesson_id: str, step_id: str, updates: dict) -> bool:
     try:
        # --- Extract skills and metadata from updates ---
        skills = updates.pop("skills", None)
        skill_metadata = updates.pop("skill_metadata", None)

        # --- Update core step fields in 'steps' table ---
        def _update_step():
            response = (
                supabase_client.client
                .from_("steps")
                .update(updates)
                .eq("step_id", step_id)
                .eq("lesson_id", lesson_id)
                .execute()
            )
            return response.data

        updated = await run_in_threadpool(_update_step)
        if not updated:
            logger.warning(
                "Step update failed (not found)",
                extra={"lesson_id": lesson_id, "step_id": step_id},
            )
            return False

        # --- Update skills if present ---
        if skills:
            skill_rows = []
            for s in skills:
                skill = Skill(**s) if isinstance(s, dict) else s
                skill_rows.append(
                    {
                        "skill_id": str(skill.skill_id or uuid.uuid4()),
                        "lesson_id": lesson_id,
                        "step_id": step_id,
                        "name": skill.name,
                        "color": skill.color,
                        "category": skill.category,
                        "icon_url": skill.icon_url,
                    }
                )
            supabase_client.client.from_("skills").upsert(skill_rows).execute()

        # --- Update skill metadata if present ---
        if skill_metadata:
            metadata_rows = []
            for m in skill_metadata:
                meta = SkillMetadata(**m) if isinstance(m, dict) else m
                metadata_rows.append(
                    {
                        "metadata_id": str(meta.metadata_id or uuid.uuid4()),
                        "lesson_id": lesson_id,
                        "step_id": step_id,
                        "supporting_question": meta.supporting_question,
                        "media": meta.media,
                    }
                )
            supabase_client.client.from_("skill_metadata").upsert(metadata_rows).execute()

        logger.info(
            "Step updated successfully",
            extra={"lesson_id": lesson_id, "step_id": step_id},
        )
        return True

     except Exception as e:
        logger.error("Error updating step", extra={"error": str(e)})
        raise DatabaseError(f"Failed to update step: {str(e)}")

    # --- User lesson statistics ---
    async def get_lesson_statistics(self, user_id: str) -> dict:
        try:
            lessons = await self.get_user_lessons(user_id, limit=1000)
            if not lessons:
                return {
                    "total_lessons": 0,
                    "subjects": [],
                    "most_used_skills": [],
                    "average_difficulty": 0,
                }

            subjects = list(set(lesson.subject for lesson in lessons))
            total_lessons = len(lessons)
            all_difficulties = []
            skill_counts = {}
            for lesson in lessons:
                for step in getattr(lesson, "steps", []):
                    all_difficulties.append(step.difficulty)
                    for skill in getattr(step, "skills", []):
                        skill_counts[skill.name] = skill_counts.get(skill.name, 0) + 1

            avg_difficulty = (
                sum(all_difficulties) / len(all_difficulties)
                if all_difficulties
                else 0
            )
            most_used_skills = sorted(
                skill_counts.items(), key=lambda x: x[1], reverse=True
            )[:5]

            stats = {
                "total_lessons": total_lessons,
                "subjects": subjects,
                "most_used_skills": [skill for skill, _ in most_used_skills],
                "average_difficulty": round(avg_difficulty, 2),
            }
            logger.info(
                "Lesson statistics calculated",
                extra={"user_id": user_id, "stats": stats},
            )
            return stats
        except Exception as e:
            logger.error(
                "Error calculating lesson statistics",
                extra={"error": str(e), "user_id": user_id},
            )
            return {
                "total_lessons": 0,
                "subjects": [],
                "most_used_skills": [],
                "average_difficulty": 0,
            }


# Singleton instance
storage_service = StorageService()
