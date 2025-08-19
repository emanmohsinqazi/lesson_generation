from typing import List, Dict, Any, Optional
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

    async def get_lesson(self, lesson_id: str) -> Optional[Lesson]:
        """
        Get a lesson by ID and return a Lesson model instance.
        This method constructs the complete Lesson object with all its steps, skills, and metadata.
        """
        try:
            # Get the lesson details using the existing method
            lesson_details = await self.get_lesson_with_details(lesson_id)
            
            if not lesson_details or not lesson_details.get("lesson"):
                return None
            
            lesson_data = lesson_details["lesson"]
            steps_data = lesson_details["steps"]
            skills_data = lesson_details["skills"]
            metadata_data = lesson_details["skill_metadata"]
            
            # Build Step objects with their skills and metadata
            steps = []
            for step_data in steps_data:
                step_id = step_data["step_id"]
                
                # Get skills for this step
                step_skills = [
                    Skill(
                        name=skill["name"],
                        color=skill["color"],
                        icon_url=skill.get("icon_url", ""),
                        pd_resources=skill.get("pd_resources", []),
                        category=skill.get("category", "")
                    )
                    for skill in skills_data if skill["step_id"] == step_id
                ]
                
                # Get metadata for this step
                step_metadata = [
                    SkillMetadata(
                        supporting_question=meta.get("supporting_question", ""),
                        media=meta.get("media", [])
                    )
                    for meta in metadata_data if meta["step_id"] == step_id
                ]
                
                # Create Step object
                step = Step(
                    title=step_data.get("title", ""),
                    difficulty=step_data.get("difficulty", 0.5),
                    description=step_data.get("description", ""),
                    step_definitions=step_data.get("step_definitions", []),
                    type=step_data.get("type", "SayIt"),
                    complexity_level=step_data.get("complexity_level", "Getting Started"),
                    complexity_level_description=step_data.get("complexity_level_description", ""),
                    teacher_instructions=step_data.get("teacher_instructions", []),
                    time_allocated_minutes=step_data.get("time_allocated_minutes", 10),
                    time_rationale=step_data.get("time_rationale", ""),
                    step_order=step_data.get("step_order", len(steps) + 1),
                    skills=step_skills,
                    skill_metadata=step_metadata
                )
                steps.append(step)
            
            # Sort steps by step_order
            steps.sort(key=lambda x: x.step_order)
            
            # Create Lesson object
            lesson = Lesson(
                lesson_id=lesson_data["lesson_id"],
                user_id=lesson_data["user_id"],
                organization_id=lesson_data.get("organization_id"),
                grade=lesson_data.get("grade", ""),
                subject=lesson_data.get("subject", ""),
                curriculum=lesson_data.get("curriculum", ""),
                available_time_minutes=lesson_data.get("available_time_minutes", 45),
                program=lesson_data.get("program", ""),
                learning_objective=lesson_data.get("learning_objective", ""),
                topic=lesson_data.get("topic", ""),
                lesson_generation_count=lesson_data.get("lesson_generation_count", 1),
                lesson_title=lesson_data.get("lesson_title", ""),
                lesson_no=lesson_data.get("lesson_no", 1),
                pd_resources=lesson_data.get("pd_resources", []),
                pd_resources_with_scores=lesson_data.get("pd_resources_with_scores", []),
                pd_resources_pdfs=lesson_data.get("pd_resources_pdfs", []),
                pd_resources_pdfs_with_scores=lesson_data.get("pd_resources_pdfs_with_scores", []),
                keywords=lesson_data.get("keywords", []),
                steps=steps
            )
            
            return lesson

        except Exception as e:
            logger.error("Error retrieving lesson", exc_info=True, extra={"lesson_id": lesson_id})
            raise DatabaseError(f"Failed to retrieve lesson: {str(e)}")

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

    async def update_lesson(self, lesson_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update lesson fields in the database.
        """
        try:
            response = self.client.table("lessons").update(updates).eq("lesson_id", lesson_id).execute()
            
            # Check if the update was successful
            success = len(response.data) > 0
            
            if success:
                logger.info("Lesson updated successfully", extra={"lesson_id": lesson_id, "fields_updated": list(updates.keys())})
            else:
                logger.warning("No lesson found to update", extra={"lesson_id": lesson_id})
            
            return success

        except Exception as e:
            logger.error("Error updating lesson", exc_info=True, extra={"lesson_id": lesson_id, "updates": updates})
            raise DatabaseError(f"Failed to update lesson: {str(e)}")

    async def delete_lesson(self, lesson_id: str, user_id: str) -> bool:
        """
        Delete a lesson and all its associated data.
        """
        try:
            # Delete in reverse order of foreign key dependencies
            self.client.table("skill_metadata").delete().eq("lesson_id", lesson_id).execute()
            self.client.table("skills").delete().eq("lesson_id", lesson_id).execute()
            self.client.table("steps").delete().eq("lesson_id", lesson_id).execute()
            
            # Delete the lesson itself with user verification
            response = self.client.table("lessons").delete().eq("lesson_id", lesson_id).eq("user_id", user_id).execute()
            
            success = len(response.data) > 0
            
            if success:
                logger.info("Lesson deleted successfully", extra={"lesson_id": lesson_id, "user_id": user_id})
            else:
                logger.warning("No lesson found to delete or user mismatch", extra={"lesson_id": lesson_id, "user_id": user_id})
            
            return success

        except Exception as e:
            logger.error("Error deleting lesson", exc_info=True, extra={"lesson_id": lesson_id, "user_id": user_id})
            raise DatabaseError(f"Failed to delete lesson: {str(e)}")

    async def get_user_lessons(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get all lessons for a user (returns raw data, not Lesson objects for performance).
        """
        try:
            response = self.client.table("lessons").select("*").eq("user_id", user_id).limit(limit).execute()
            
            logger.info("User lessons retrieved", extra={"user_id": user_id, "count": len(response.data)})
            return response.data

        except Exception as e:
            logger.error("Error retrieving user lessons", exc_info=True, extra={"user_id": user_id})
            raise DatabaseError(f"Failed to retrieve user lessons: {str(e)}")

    async def get_lesson_by_id(self, lesson_id: str) -> Optional[Dict[str, Any]]:
        """
        Get basic lesson data by ID (returns raw data, not full Lesson object).
        """
        try:
            response = self.client.table("lessons").select("*").eq("lesson_id", lesson_id).single().execute()
            
            if response.data:
                logger.info("Lesson retrieved by ID", extra={"lesson_id": lesson_id})
                return response.data
            else:
                logger.warning("No lesson found", extra={"lesson_id": lesson_id})
                return None

        except Exception as e:
            logger.error("Error retrieving lesson by ID", exc_info=True, extra={"lesson_id": lesson_id})
            raise DatabaseError(f"Failed to retrieve lesson: {str(e)}")