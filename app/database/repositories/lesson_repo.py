from typing import List, Dict, Any
from uuid import UUID
from app.database.supabase_client import supabase_client
from app.models.lesson import Lesson, Step, Skill, SkillMetadata
from app.utils.exceptions import DatabaseError
from app.utils.logging import get_logger

logger = get_logger(__name__)


class LessonRepository:
    def __init__(self):
        self.client = supabase_client.client

    async def create_lesson(self, lesson: Lesson, steps: List[Step]) -> str:
        try:
            
            lesson_data = lesson.dict(exclude_unset=True)
            lesson_response = self.client.table("lessons").insert(lesson_data).execute()
            lesson_id = UUID(lesson_response.data[0]["lesson_id"])

            for step in steps:
                
                step_data = {
                    "lesson_id": str(lesson_id),
                    "title": step.title,
                    "difficulty": step.difficulty,
                    "description": step.description,
                    "step_definitions": step.step_definitions,
                    "type": step.type,
                    "complexity_level": step.complexity_level,
                    "complexity_level_description": step.complexity_level_description,
                    "teacher_instructions": step.teacher_instructions,
                    "time_allocated_minutes": step.time_allocated_minutes,
                    "time_rationale": step.time_rationale,
                }
                step_response = self.client.table("steps").insert(step_data).execute()
                step_id = step_response.data[0]["step_id"]

                
                for skill in step.skills:
                    skill_data = {
                        "lesson_id": str(lesson_id),
                        "step_id": step_id,
                        "name": skill.name,
                        "color": skill.color,
                        "icon_url": skill.icon_url,
                        "pd_resources": skill.pd_resources,
                        "category": skill.category,
                    }
                    self.client.table("skills").insert(skill_data).execute()

                
                for meta in step.skill_metadata:
                    meta_data = {
                        "lesson_id": str(lesson_id),
                        "step_id": step_id,
                        "supporting_question": meta.supporting_question,
                        "media": meta.media,
                    }
                    self.client.table("skill_metadata").insert(meta_data).execute()

            logger.info("Lesson saved successfully", extra={"lesson_id": str(lesson_id), "user_id": lesson.user_id})
            return str(lesson_id)

        except Exception as e:
            logger.error("Error saving lesson", exc_info=True, extra={"user_id": lesson.user_id})
            raise DatabaseError(f"Failed to save lesson: {str(e)}")

    async def get_lesson_with_details(self, lesson_id: str) -> Dict[str, Any]:
        try:
            lesson_data = self.client.table("lessons").select("*").eq("lesson_id", lesson_id).single().execute().data
            steps_data = self.client.table("steps").select("*").eq("lesson_id", lesson_id).execute().data
            skills_data = self.client.table("skills").select("*").eq("lesson_id", lesson_id).execute().data
            metadata_data = self.client.table("skill_metadata").select("*").eq("lesson_id", lesson_id).execute().data

            return {
                "lesson": lesson_data,
                "steps": steps_data,
                "skills": skills_data,
                "skill_metadata": metadata_data
            }

        except Exception as e:
            logger.error("Error retrieving lesson with details", exc_info=True)
            raise DatabaseError("Failed to retrieve lesson data")
