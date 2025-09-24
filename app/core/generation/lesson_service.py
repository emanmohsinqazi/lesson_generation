from typing import Optional, List, Dict, Set, Any
from uuid import uuid4
import json
import os
import random
from datetime import datetime
from app.models.requests import LessonRequest
from app.models.responses import LessonResponse
from app.utils.logging import get_logger
from app.core.generation.lesson_generator import generate_lesson_plan
from app.core.generation.transformer import transform_llm_output_to_lesson_response
from app.services.storage_service import storage_service
from app.core.generation.manual_call import generate_manual_lesson_plan
from app.core.generation.get_resources_url import get_pd_resource_url_with_learning_objective, get_relevant_videos
from app.core.generation.learning_objective_generator import generate_learning_objective
from app.core.generation.key_learning import generate_badge_objectives
from app.core.generation.thinking_lens_generator import generate_thinking_lens
from app.core.generation.keyword_generator import generate_lesson_specific_keywords
from app.core.generation.save_adaptive_lesson import save_adaptive_lesson_plan

logger = get_logger(__name__)

class LessonService:
    def __init__(self):
        self.image_desc_dict = {}
        self.pdf_desc_dict = {}
        self._load_resource_descriptions()
    
    def _load_resource_descriptions(self):
        """Load resource descriptions from JSON files"""
        image_desc_path = r"scripts/image_descriptions.json"
        pdf_desc_path = r"scripts/pdf_descriptions_short.json"
        
        try:
            with open(image_desc_path, "r", encoding="utf-8") as f:
                image_descriptions = json.load(f)
            with open(pdf_desc_path, "r", encoding="utf-8") as f:
                pdf_descriptions = json.load(f)
            
            self.image_desc_dict = {
                item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                for item in image_descriptions
            }
            self.pdf_desc_dict = {
                item.get("filename") or item.get("File_name"): item.get("description") or item.get("Description", "")
                for item in pdf_descriptions
            }
        except Exception as e:
            logger.warning(f"Failed to load resource descriptions: {str(e)}")
    
    async def check_existing_lesson(self, user_id: str, topic: str) -> bool:
        """Check if user already has a lesson for this topic"""
        existing_lesson = await storage_service.get_lesson_by_user_and_topic(
            user_id=user_id,
            topic=topic.strip().lower()
        )
        return existing_lesson is not None
    
    async def get_shared_pd_resources(self, learning_objective: Optional[str]) -> tuple[List[Dict], List[Dict]]:
        """Get shared PD resources for the learning objective"""
        all_pd_resources_img_with_scores = []
        all_pd_resources_pdfs_with_scores = []
        
        if learning_objective:
            try:
                shared_resource_urls = get_pd_resource_url_with_learning_objective(
                    learning_objective=learning_objective
                )
                all_pd_resources_img_with_scores.extend(
                    shared_resource_urls.get("pd_resources_with_scores", [])
                )
                all_pd_resources_pdfs_with_scores.extend(
                    shared_resource_urls.get("pd_resources_pdfs_with_scores", [])
                )
            except Exception as e:
                logger.warning("PD resource fetch failed with provided objective", extra={"error": str(e)})
        
        return all_pd_resources_img_with_scores, all_pd_resources_pdfs_with_scores
    
    async def generate_single_lesson(
        self,
        request: LessonRequest,
        lesson_no: int,
        user_id: str,
        used_keywords: Set[str],
        all_pd_resources_img_with_scores: List[Dict],
        all_pd_resources_pdfs_with_scores: List[Dict]
    ) -> LessonResponse:
        """Generate a single lesson plan"""
        lesson_id = str(uuid4())
        topic = request.topic.strip()
        difficulty = 0.5 if request.complexity_mode == "automatic" else request.difficulty or 0.5
        step_difficulties = [difficulty] * request.step_count

        # --- Generate base lesson ---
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
            raise Exception("Failed to generate lesson plan")

        result = transform_llm_output_to_lesson_response(result, {
            **request.dict(),
            "difficulty": difficulty,
            "step_difficulties": step_difficulties
        })

        
        youtube_links: List[Dict[str, Any]] = []
        seen_ids = set()

        for step in result.get("steps", []):
            step_title = step.get("title", "")
            step_desc = step.get("description", "")
            step_skill = step.get("skill", "")

            matches = get_relevant_videos(topic, step_skill, step_title, step_desc, top_k=1)
            for match in matches:
                vid_id = match["id"]
                if vid_id not in seen_ids:
                    youtube_links.append(match)
                    seen_ids.add(vid_id)

        result["youtube_links"] = youtube_links

        
        lesson_title = result.get("lesson_title", f"Lesson on {topic}")
        current_learning_objective = await self._get_or_generate_learning_objective(
            request, result, lesson_title, topic, 
            all_pd_resources_img_with_scores, all_pd_resources_pdfs_with_scores
        )
        lesson_specific_keywords = await self._generate_lesson_keywords(
            result, lesson_no, lesson_title, topic, request, used_keywords
        )

        for kw in lesson_specific_keywords:
            used_keywords.add(kw["word"].lower())

        pd_resources_obj = self._prepare_pd_resources(
            all_pd_resources_pdfs_with_scores, all_pd_resources_img_with_scores
        )
        thinking_lens = generate_thinking_lens(
            lesson_title=lesson_title,
            topic=topic,
            subject=request.subject,
            grade=request.grade
        )
        badge_objectives = generate_badge_objectives(
            topic=topic, 
            subject=request.subject, 
            grade=request.grade
        )

        await save_adaptive_lesson_plan(
            lesson_id=lesson_id,
            request=request,
            blocks=result.get("blocks", []),
            metadata=result.get("metadata", {}),
            user_id=user_id,
            steps=result.get("steps", []),
            topic=topic,
            lesson_count=request.lesson_generation_count,
            lesson_title=lesson_title,
            lesson_no=lesson_no,
            pd_resources=pd_resources_obj,
            badge_objectives=badge_objectives,
            learning_objective=current_learning_objective,
            keywords=lesson_specific_keywords,
            thinking_lens=thinking_lens,
            youtube_links=youtube_links
        )

        return LessonResponse(
            lesson_id=lesson_id,
            user_id=user_id,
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
            thinking_lens=thinking_lens,
            youtube_links=result.get("youtube_links", [])
        )

    async def _get_or_generate_learning_objective(
        self, 
        request: LessonRequest, 
        result: Dict, 
        lesson_title: str, 
        topic: str,
        all_pd_resources_img_with_scores: List[Dict],
        all_pd_resources_pdfs_with_scores: List[Dict]
    ) -> str:
        """Get existing or generate new learning objective"""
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
                all_pd_resources_img_with_scores.extend(
                    resource_urls.get("pd_resources_with_scores", [])
                )
                all_pd_resources_pdfs_with_scores.extend(
                    resource_urls.get("pd_resources_pdfs_with_scores", [])
                )
            except Exception as e:
                logger.warning("Objective/PD fetch failed", extra={"error": str(e)})
                current_learning_objective = ""

        return current_learning_objective

    async def _generate_lesson_keywords(
        self, 
        result: Dict, 
        lesson_no: int, 
        lesson_title: str, 
        topic: str, 
        request: LessonRequest, 
        used_keywords: Set[str]
    ) -> List[Dict]:
        """Generate lesson-specific keywords"""
        keyword_count = random.randint(8, 12)
        return await generate_lesson_specific_keywords(
            lesson_content=result,
            lesson_no=lesson_no,
            lesson_title=lesson_title,
            topic=topic,
            subject=request.subject,
            grade=request.grade,
            used_keywords=used_keywords,
            max_keywords=keyword_count
        )

    def _prepare_pd_resources(
        self, 
        all_pd_resources_pdfs_with_scores: List[Dict], 
        all_pd_resources_img_with_scores: List[Dict]
    ) -> Dict:
        """Prepare PD resources object"""
        pdf_resource = all_pd_resources_pdfs_with_scores[0] if all_pd_resources_pdfs_with_scores else {}
        img_resource = all_pd_resources_img_with_scores[0] if all_pd_resources_img_with_scores else {}

        return {
            "pd_resource_pdf_url": pdf_resource.get("url"),
            "pd_resource_pdf_score": pdf_resource.get("score"),
            "pd_resource_pdf_file_name": os.path.basename(pdf_resource["url"]) if pdf_resource.get("url") else None,
            "pd_resource_pdf_description": self.pdf_desc_dict.get(os.path.basename(pdf_resource["url"]), "") if pdf_resource.get("url") else None,
            "pd_resource_img_url": img_resource.get("url"),
            "pd_resource_img_score": img_resource.get("score"),
            "pd_resource_img_file_name": os.path.basename(img_resource["url"]) if img_resource.get("url") else None,
            "pd_resource_img_description": self.image_desc_dict.get(os.path.basename(img_resource["url"]), "") if img_resource.get("url") else None
        }

    async def generate_multiple_lessons(
        self, 
        request: LessonRequest, 
        user_id: str
    ) -> List[LessonResponse]:
        """Generate multiple lesson plans"""
        responses = []
        used_keywords = set()
        all_pd_resources_img_with_scores, all_pd_resources_pdfs_with_scores = await self.get_shared_pd_resources(
            request.learning_objective
        )
        for lesson_no in range(1, request.lesson_generation_count + 1):
            lesson_response = await self.generate_single_lesson(
                request=request,
                lesson_no=lesson_no,
                user_id=user_id,
                used_keywords=used_keywords,
                all_pd_resources_img_with_scores=all_pd_resources_img_with_scores,
                all_pd_resources_pdfs_with_scores=all_pd_resources_pdfs_with_scores
            )
            responses.append(lesson_response)

        return responses

    async def get_lesson_by_id(self, lesson_id: str, user_id: str) -> LessonResponse:
        """Retrieve a lesson by ID"""
        lesson = await storage_service.get_lesson_by_id(lesson_id)
        if not lesson:
            raise Exception("Lesson not found")

        if lesson.get("user_id") != user_id:
            raise Exception("Access denied")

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

lesson_service = LessonService()
