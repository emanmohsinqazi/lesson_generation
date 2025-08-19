from typing import List, Optional
from uuid import UUID
from app.database.repositories.lesson_repo import LessonRepository
from app.models.lesson import Lesson
from app.utils.exceptions import DatabaseError
from app.utils.logging import get_logger
from app.database.supabase_client import supabase_client
from fastapi.concurrency import run_in_threadpool

logger = get_logger(__name__)


class StorageService:
    """Service for managing lesson storage operations"""

    def __init__(self):
        self.lesson_repo = LessonRepository()

    async def get_lesson_by_user_and_topic(self, user_id: str, topic: str) -> Optional[Lesson]:
        def _check_existing():
            response = supabase_client.client \
                .from_("lessons") \
                .select("*") \
                .eq("user_id", user_id) \
                .eq("topic", topic) \
                .limit(1) \
                .execute()
            return response.data

        existing = await run_in_threadpool(_check_existing)
        print(existing)
        return Lesson(**existing[0]) if existing else None

    async def save_lesson(self, lesson: Lesson) -> UUID:
        try:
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

               
                "pd_resources": lesson.pd_resources or [],                               
                "pd_resources_with_scores": getattr(lesson, "pd_resources_with_scores", []),  
                "pd_resources_pdfs": lesson.pd_resources_pdfs or [],                     
                "pd_resources_pdfs_with_scores": getattr(lesson, "pd_resources_pdfs_with_scores", []),  
                "keywords": lesson.keywords or []                                        
            }

            
            lesson_response = supabase_client.client \
                .from_("lessons") \
                .insert(lesson_data) \
                .execute()

            lesson_id = UUID(lesson_response.data[0]["lesson_id"])

            
            for step in lesson.steps:
                step_data = {
                    "lesson_id": str(lesson_id),
                    "title": step.title,
                    "difficulty": step.difficulty,
                    "description": step.description,
                    "step_definitions": step.step_definitions,
                    "type": step.type,
                    "complexity_level": step.complexity_level,
                    "time_allocated_minutes": step.time_allocated_minutes,
                    "complexity_level_description": step.complexity_level_description,
                    "teacher_instructions": step.teacher_instructions,
                    "time_rationale": step.time_rationale,
                    "step_order": step.step_order,
                }

                step_response = supabase_client.client \
                    .from_("steps") \
                    .insert(step_data) \
                    .execute()

                step_id = step_response.data[0]["step_id"]

                
                for skill in step.skills:
                    skill_data = {
                        "lesson_id": str(lesson_id),
                        "step_id": str(step_id),
                        "name": skill.name,
                        "color": skill.color,
                        "icon_url": skill.icon_url,
                        "category": skill.category,
                    }
                    supabase_client.client.from_("skills").insert(skill_data).execute()

                
                for meta in step.skill_metadata:
                    meta_data = {
                        "lesson_id": str(lesson_id),
                        "step_id": str(step_id),
                        "supporting_question": meta.supporting_question,
                        "media": meta.media,
                    }
                    supabase_client.client.from_("skill_metadata").insert(meta_data).execute()

            logger.info("Lesson saved successfully", extra={
                "lesson_id": str(lesson_id),
                "user_id": str(lesson.user_id)
            })

            return lesson_id

        except Exception as e:
            logger.error("Error saving lesson", extra={
                "error": str(e),
                "lesson_id": None,
                "user_id": str(lesson.user_id)
            })
            raise DatabaseError(f"Failed to save lesson: {str(e)}")



    async def get_lesson(self, lesson_id: str) -> Optional[Lesson]:
        try:
            return await self.lesson_repo.get_lesson(lesson_id)
        except Exception as e:
            logger.error("Error retrieving lesson", extra={"error": str(e), "lesson_id": lesson_id})
            raise DatabaseError(f"Failed to retrieve lesson: {str(e)}")

    async def get_user_lessons(self, user_id: str, limit: int = 50) -> List[Lesson]:
        try:
            def _fetch_lessons():
                response = supabase_client.client.from_("lessons").select("*").eq("user_id", user_id).limit(limit).execute()
                return response.data

            lessons_raw = await run_in_threadpool(_fetch_lessons)
            lessons = [Lesson(**lesson) for lesson in lessons_raw] if lessons_raw else []

            logger.info("User lessons retrieved", extra={"user_id": user_id, "count": len(lessons)})
            return lessons
        except Exception as e:
            logger.error("Error retrieving user lessons", extra={"error": str(e), "user_id": user_id})
            raise DatabaseError(f"Failed to retrieve user lessons: {str(e)}")

    async def update_lesson(self, lesson_id: str, user_id: str, updates: dict) -> bool:
        try:
            lesson = await self.get_lesson(lesson_id)
            if not lesson or str(lesson.user_id) != str(user_id):
                logger.warning("Unauthorized lesson update attempt", extra={"lesson_id": lesson_id, "user_id": user_id})
                return False

            success = await self.lesson_repo.update_lesson(lesson_id, updates)

            if success:
                logger.info("Lesson updated successfully", extra={"lesson_id": lesson_id})

            return success
        except Exception as e:
            logger.error("Error updating lesson", extra={"error": str(e), "lesson_id": lesson_id})
            raise DatabaseError(f"Failed to update lesson: {str(e)}")

    async def delete_lesson(self, lesson_id: str, user_id: str) -> bool:
        try:
            success = await self.lesson_repo.delete_lesson(lesson_id, user_id)

            if success:
                logger.info("Lesson deleted successfully", extra={"lesson_id": lesson_id})
            else:
                logger.warning("Lesson deletion failed", extra={"lesson_id": lesson_id, "user_id": user_id})

            return success
        except Exception as e:
            logger.error("Error deleting lesson", extra={"error": str(e), "lesson_id": lesson_id})
            raise DatabaseError(f"Failed to delete lesson: {str(e)}")

    async def get_lesson_statistics(self, user_id: str) -> dict:
        try:
            lessons = await self.get_user_lessons(user_id, limit=1000)

            if not lessons:
                return {
                    'total_lessons': 0,
                    'subjects': [],
                    'most_used_skills': [],
                    'average_difficulty': 0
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

            avg_difficulty = sum(all_difficulties) / len(all_difficulties) if all_difficulties else 0
            most_used_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:5]

            stats = {
                'total_lessons': total_lessons,
                'subjects': subjects,
                'most_used_skills': [skill for skill, _ in most_used_skills],
                'average_difficulty': round(avg_difficulty, 2)
            }

            logger.info("Lesson statistics calculated", extra={"user_id": user_id, "stats": stats})
            return stats

        except Exception as e:
            logger.error("Error calculating lesson statistics", extra={"error": str(e), "user_id": user_id})
            return {
                'total_lessons': 0,
                'subjects': [],
                'most_used_skills': [],
                'average_difficulty': 0
            }


# Singleton instance
storage_service = StorageService()
