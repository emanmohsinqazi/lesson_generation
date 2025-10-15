from typing import List, Optional, Union
from fastapi.concurrency import run_in_threadpool
from app.models.lesson import Lesson, Step, Skill, SkillMetadata, PDResources, Keyword
from app.models.responses import LessonResponse, LessonBlock
from app.database.repositories.lesson_repo import LessonRepository
from app.database.supabase_client import supabase_client
from app.utils.logging import get_logger
from app.utils.exceptions import DatabaseError
import uuid
from datetime import datetime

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

  
    @staticmethod
    async def get_lesson_by_id(lesson_id: str) -> Lesson:
        # Fetch lesson data
        lesson_rows = await run_in_threadpool(lambda:
            supabase_client.client
                .from_("lessons")
                .select("*")
                .eq("lesson_id", lesson_id)
                .execute()
        )
        if not lesson_rows.data:
            return None
        lesson_data = lesson_rows.data[0]

        # Fetch steps
        steps_rows = await run_in_threadpool(lambda:
            supabase_client.client
                .from_("steps")
                .select("*")
                .eq("lesson_id", lesson_id)
                .order("step_order")
                .execute()
        )

        steps_list = []
        for step_row in steps_rows.data:
            # Fetch skills
            skills_rows = await run_in_threadpool(lambda:
                supabase_client.client
                    .from_("skills")
                    .select("*")
                    .eq("step_id", step_row["step_id"])
                    .execute()
            )

            # Fetch skill metadata
            skill_meta_rows = await run_in_threadpool(lambda:
                supabase_client.client
                    .from_("skill_metadata")
                    .select("*")
                    .eq("step_id", step_row["step_id"])
                    .execute()
            )

            # Handle teacher_instructions (ensure list of strings)
            teacher_instrs = []
            raw_instrs = step_row.get("teacher_instructions") or []
            if isinstance(raw_instrs, str):
                import json
                try:
                    parsed = json.loads(raw_instrs)
                    if isinstance(parsed, list):
                        teacher_instrs = [str(x.get("text", x)) if isinstance(x, dict) else str(x) for x in parsed]
                except Exception:
                    teacher_instrs = [raw_instrs]
            elif isinstance(raw_instrs, list):
                teacher_instrs = [str(x.get("text", x)) if isinstance(x, dict) else str(x) for x in raw_instrs]

            # Map skills
            skills = [
                {
                    "name": s.get("name"),
                    "color": s.get("color"),
                    "category": s.get("category"),
                    "icon_url": s.get("icon_url")
                } for s in (skills_rows.data or [])
            ]

            # Map skill_metadata - FIXED: supporting_questions as list
            skill_metadata = []
            for sm in (skill_meta_rows.data or []):
                supporting_questions = sm.get("supporting_questions", [])
                
                # Handle backward compatibility
                if not supporting_questions:
                    single_q = sm.get("supporting_question")
                    supporting_questions = [single_q] if single_q else []
                
                skill_metadata.append({
                    "supporting_questions": supporting_questions,
                    "media": sm.get("media", [])
                })

            # Step keywords
            keywords = step_row.get("keywords", [])

            steps_list.append(Step(
                step_id=step_row.get("step_id"),
                lesson_id=step_row.get("lesson_id"),
                title=step_row.get("title", ""),
                description=step_row.get("description", ""),
                step_definition=step_row.get("step_definition", ""),
                difficulty=step_row.get("difficulty", 0.5),
                type=step_row.get("type", ""),
                complexity_level=step_row.get("complexity_level", ""),
                complexity_level_description=step_row.get("complexity_level_description", ""),
                teacher_instructions=teacher_instrs,
                time_allocated_minutes=step_row.get("time_allocated_minutes", 0),
                time_rationale=step_row.get("time_rationale", ""),
                skills=skills,
                skill_metadata=skill_metadata,
                keywords=keywords,
                step_order=step_row.get("step_order", 0)
            ))

        # Build Lesson object
        lesson = Lesson(
            lesson_id=lesson_data.get("lesson_id"),
            lesson_title=lesson_data.get("lesson_title", ""),
            lesson_no=lesson_data.get("lesson_no", 1),
            topic=lesson_data.get("topic", ""),
            user_id=lesson_data.get("user_id"),
            grade=lesson_data.get("grade"),
            subject=lesson_data.get("subject"),
            organization_id=lesson_data.get("organization_id"),
            curriculum=lesson_data.get("curriculum"),
            available_time_minutes=lesson_data.get("available_time_minutes", 0),
            program=lesson_data.get("program"),
            learning_objective=lesson_data.get("learning_objective"),
            lesson_generation_count=lesson_data.get("lesson_generation_count", 0),
            steps=steps_list,
            pd_resources=lesson_data.get("pd_resources", {}),
            keywords=lesson_data.get("keywords", []),
            youtube_links=lesson_data.get("youtube_links", []),
            badge_objectives=lesson_data.get("badge_objectives", []), 
            generated_at=datetime.utcnow().isoformat()
        )

        return lesson
        
    async def get_lesson(self, lesson_id: str):
        response = supabase_client.client.table("lessons").select("*").eq("lesson_id", lesson_id).single().execute()
        if response.data:
            return Lesson(**response.data)  
        return None
        
    async def get_step_by_id(self, lesson_id: str, step_id: str) -> Step:
        def _fetch():
            response = (
                supabase_client.client
                .from_("steps")
                .select("*")
                .eq("lesson_id", lesson_id)
                .eq("step_id", step_id)
                .execute()
            )
            return response.data

        rows = await run_in_threadpool(_fetch)
        if not rows:
            raise ValueError(f"Step {step_id} not found for lesson {lesson_id}")
        row = rows[0]

        # Map skills
        skills_data = row.get("skills") or []
        skills = [Skill(**s) for s in skills_data if s and isinstance(s, dict)]

        # Map skill metadata - FIXED: supporting_questions as list
        skill_metadata_data = row.get("skill_metadata") or []
        skill_metadata_list = []
        for sm in skill_metadata_data:
            if sm and isinstance(sm, dict):
                supporting_questions = sm.get("supporting_questions", [])
                
                # Backward compatibility
                if not supporting_questions:
                    single_q = sm.get("supporting_question")
                    supporting_questions = [single_q] if single_q else []
                
                skill_metadata_list.append(SkillMetadata(
                    supporting_questions=supporting_questions,
                    media=sm.get("media", []),
                    metadata_id=sm.get("metadata_id")
                ))

        # Teacher instructions
        teacher_instructions = row.get("teacher_instructions") or []
        teacher_instructions = [{"text": instr} if isinstance(instr, str) else instr for instr in teacher_instructions]

        # Step definitions
        step_definitions = row.get("step_definitions") or []
        step_definitions = [{"text": s} if isinstance(s, str) else s for s in step_definitions]

        return Step(
            step_id=row.get("step_id"),
            lesson_id=row.get("lesson_id"),
            title=row.get("title", ""),
            description=row.get("description", ""),
            type=row.get("type", "SayIt"),
            difficulty=row.get("difficulty"),
            complexity_level=row.get("complexity_level"),
            complexity_level_description=row.get("complexity_level_description"),
            time_allocated_minutes=row.get("time_allocated_minutes", 10),
            time_rationale=row.get("time_rationale", ""),
            teacher_instructions=teacher_instructions,
            step_definitions=step_definitions,
            skills=skills,
            skill_metadata=skill_metadata_list,
            step_order=row.get("step_order", 1)
        )
    
    @staticmethod
    async def get_lesson_response_by_id(lesson_id: str, user_id: str):
        from app.core.generation.keyword_generator import get_keyword_definition
        """
        Fetch lesson by ID and build a fully enriched LessonResponse object
        with steps, skills, skill metadata, teacher instructions, PD resources,
        keywords (with definitions), and step_definitions as a list.
        """
        # --- Fetch lesson ---
        lesson_rows = await run_in_threadpool(lambda:
            supabase_client.client
                .from_("lessons")
                .select("*")
                .eq("lesson_id", lesson_id)
                .execute()
        )
        if not lesson_rows.data:
            return None
        lesson_data = lesson_rows.data[0]

        # --- Fetch steps ---
        steps_rows = await run_in_threadpool(lambda:
            supabase_client.client
                .from_("steps")
                .select("*")
                .eq("lesson_id", lesson_id)
                .order("step_order")
                .execute()
        )

        steps_list = []
        for step_row in steps_rows.data:
            # Fetch skills
            skills_rows = await run_in_threadpool(lambda:
                supabase_client.client
                    .from_("skills")
                    .select("*")
                    .eq("step_id", step_row["step_id"])
                    .execute()
            )
            # Fetch skill metadata
            skill_meta_rows = await run_in_threadpool(lambda:
                supabase_client.client
                    .from_("skill_metadata")
                    .select("*")
                    .eq("step_id", step_row["step_id"])
                    .execute()
            )

            # Flatten step_definition to list
            step_definitions = []
            raw_def = step_row.get("step_definition") or step_row.get("description")
            if isinstance(raw_def, list):
                step_definitions = [str(d) for d in raw_def if d]
            elif isinstance(raw_def, str):
                step_definitions = [raw_def]

            # Teacher instructions: ensure list of objects with "text"
            teacher_instructions = []
            raw_instr = step_row.get("teacher_instructions", [])
            for instr in raw_instr:
                if isinstance(instr, dict) and "text" in instr:
                    teacher_instructions.append(instr)
                elif isinstance(instr, str):
                    teacher_instructions.append({"text": instr})

            # Map skills
            skills = [
                {
                    "name": s.get("name"),
                    "color": s.get("color"),
                    "category": s.get("category"),
                    "icon_url": s.get("icon_url"),
                    "skill_id": s.get("skill_id")
                } for s in (skills_rows.data or [])
            ]

            # Map skill metadata - FIXED: supporting_questions as list
            skill_metadata = []
            for sm in (skill_meta_rows.data or []):
                supporting_questions = sm.get("supporting_questions", [])
                
                # Backward compatibility
                if not supporting_questions:
                    single_q = sm.get("supporting_question")
                    supporting_questions = [single_q] if single_q else []
                
                skill_metadata.append({
                    "supporting_questions": supporting_questions,
                    "media": sm.get("media", []),
                    "metadata_id": sm.get("metadata_id")
                })

            # Map step keywords
            keywords = step_row.get("keywords", [])

            steps_list.append({
                "title": step_row.get("title", ""),
                "description": step_row.get("description", ""),
                "step_definitions": step_definitions,
                "difficulty": step_row.get("difficulty", 0.5),
                "type": step_row.get("type", ""),
                "complexity_level": step_row.get("complexity_level", ""),
                "complexity_level_description": step_row.get("complexity_level_description", ""),
                "teacher_instructions": teacher_instructions,
                "time_allocated_minutes": step_row.get("time_allocated_minutes", 0),
                "time_rationale": step_row.get("time_rationale", ""),
                "skills": skills,
                "skill_metadata": skill_metadata,
                "keywords": keywords,
                "step_id": step_row.get("step_id"),
                "step_order": step_row.get("step_order", 0)
            })

        # --- Enrich keywords with definitions ---
        enriched_keywords = []
        for kw in lesson_data.get("keywords", []):
            word = kw.get("word") if isinstance(kw, dict) else kw
            definition = kw.get("definition") if isinstance(kw, dict) and kw.get("definition") else ""
            if not definition:
                definition = await get_keyword_definition(word)
            enriched_keywords.append({"word": word, "definition": definition})

        # --- Build PD resources object ---
        pd_resources = lesson_data.get("pd_resources", {})
        lesson_response = {
            "lesson_id": lesson_data.get("lesson_id"),
            "lesson_title": lesson_data.get("lesson_title", ""),
            "lesson_no": lesson_data.get("lesson_no", 1),
            "topic": lesson_data.get("topic", ""),
            "user_id": lesson_data.get("user_id"),
            "grade": lesson_data.get("grade"),
            "subject": lesson_data.get("subject"),
            "organization_id": lesson_data.get("organization_id"),
            "curriculum": lesson_data.get("curriculum"),
            "available_time_minutes": lesson_data.get("available_time_minutes", 0),
            "program": lesson_data.get("program"),
            "learning_objective": lesson_data.get("learning_objective"),
            "lesson_generation_count": lesson_data.get("lesson_generation_count", 0),
            "steps": steps_list,
            "pd_resources": pd_resources,
            "keywords": enriched_keywords,
            "badge_objectives": lesson_data.get("badge_objectives", []), 
            "thinking_lens": lesson_data.get("thinking_lens", ""),
            "youtube_links": [
                y if isinstance(y, str) else (y.get("url") if isinstance(y, dict) else str(y))
                for y in lesson_data.get("youtube_links", [])
            ],
            "generated_at": datetime.utcnow().isoformat()
        }

        return lesson_response
    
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

            # Save skills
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

            # Save skill metadata - FIXED: supporting_questions as list
            if step.skill_metadata:
                skill_meta_rows = []
                for m in step.skill_metadata:
                    supporting_questions = m.supporting_questions if isinstance(m.supporting_questions, list) else []
                    
                    # Ensure it's not empty
                    if not supporting_questions and hasattr(m, 'supporting_question') and m.supporting_question:
                        supporting_questions = [m.supporting_question]
                    
                    skill_meta_rows.append({
                        "metadata_id": str(getattr(m, "metadata_id", None) or uuid.uuid4()),
                        "lesson_id": str(step.lesson_id),
                        "step_id": str(step.step_id),
                        "supporting_questions": supporting_questions,
                        "media": m.media,
                    })
                supabase_client.client.from_("skill_metadata").upsert(skill_meta_rows).execute()

            logger.info("Step inserted", extra={"step_id": str(step.step_id)})
            return str(step.step_id)
        except Exception as e:
            logger.error("Error inserting step", extra={"error": str(e)})
            raise DatabaseError(f"Failed to insert step: {str(e)}")

    # --- Save full lesson with steps ---
    async def save_lesson(self, lesson: Lesson) -> str:
        # Ensure pd_resources is a PDResources object
        if isinstance(lesson.pd_resources, dict):
            pd_resources_obj = PDResources(**lesson.pd_resources)
        elif isinstance(lesson.pd_resources, PDResources):
            pd_resources_obj = lesson.pd_resources
        else:
            pd_resources_obj = PDResources()

        # Prepare lesson data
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
            "pd_resources": pd_resources_obj.dict(),
            "keywords": [kw.dict() if isinstance(kw, Keyword) else kw for kw in lesson.keywords],  
            "badge_objectives": lesson.badge_objectives or [],
            "thinking_lens": lesson.thinking_lens,
            "youtube_links": [
                y.dict() if hasattr(y, "dict") else (y if isinstance(y, dict) else str(y))
                for y in (lesson.youtube_links or [])
            ],
        }

        # Save lesson
        supabase_client.client.from_("lessons").upsert(lesson_data).execute()

        # Save steps, skills, and skill metadata
        for step in lesson.steps:
            step_obj = Step(**step) if isinstance(step, dict) else step
            step_data = {
                "step_id": str(step_obj.step_id),
                "lesson_id": str(lesson.lesson_id),
                "title": step_obj.title,
                "description": step_obj.description,
                "step_definition": step_obj.step_definitions,
                "difficulty": step_obj.difficulty,
                "type": step_obj.type,
                "complexity_level": step_obj.complexity_level,
                "complexity_level_description": step_obj.complexity_level_description,
                "time_allocated_minutes": step_obj.time_allocated_minutes,
                "time_rationale": step_obj.time_rationale,
                "teacher_instructions": step_obj.teacher_instructions or [],
                "step_order": step_obj.step_order,
            }

            supabase_client.client.from_("steps").upsert(step_data).execute()

            # Save skills
            if step_obj.skills:
                skill_rows = []
                for s in step_obj.skills:
                    skill = Skill(**s) if isinstance(s, dict) else s
                    skill_rows.append({
                        "skill_id": str(skill.skill_id or uuid.uuid4()),
                        "lesson_id": str(lesson.lesson_id),
                        "step_id": str(step_obj.step_id),
                        "name": skill.name,
                        "color": skill.color,
                        "category": skill.category,
                        "icon_url": skill.icon_url,
                    })
                supabase_client.client.from_("skills").upsert(skill_rows).execute()

            # Save skill metadata - FIXED: supporting_questions as list
            if step_obj.skill_metadata:
                metadata_rows = []
                for m in step_obj.skill_metadata:
                    metadata = SkillMetadata(**m) if isinstance(m, dict) else m
                    
                    supporting_questions = metadata.supporting_questions if isinstance(metadata.supporting_questions, list) else []
                    
                    # Backward compatibility
                    if not supporting_questions and hasattr(metadata, 'supporting_question') and metadata.supporting_question:
                        supporting_questions = [metadata.supporting_question]
                    
                    metadata_rows.append({
                        "metadata_id": str(metadata.metadata_id or uuid.uuid4()),
                        "lesson_id": str(lesson.lesson_id),
                        "step_id": str(step_obj.step_id),
                        "supporting_questions": supporting_questions,
                        "media": metadata.media,
                    })
                supabase_client.client.from_("skill_metadata").upsert(metadata_rows).execute()

        return str(lesson.lesson_id)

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
            lesson = await self.get_lesson_by_id(lesson_id)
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
            skills = updates.pop("skills", None)
            skill_metadata = updates.pop("skill_metadata", None)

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

            # Update skills if present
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

            # Update skill metadata if present - FIXED: supporting_questions as list
            if skill_metadata:
                metadata_rows = []
                for m in skill_metadata:
                    meta = SkillMetadata(**m) if isinstance(m, dict) else m
                    
                    supporting_questions = meta.supporting_questions if isinstance(meta.supporting_questions, list) else []
                    
                    # Backward compatibility
                    if not supporting_questions and hasattr(meta, 'supporting_question') and meta.supporting_question:
                        supporting_questions = [meta.supporting_question]
                    
                    metadata_rows.append(
                        {
                            "metadata_id": str(meta.metadata_id or uuid.uuid4()),
                            "lesson_id": lesson_id,
                            "step_id": step_id,
                            "supporting_questions": supporting_questions,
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