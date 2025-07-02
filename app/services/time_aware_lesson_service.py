from typing import List, Optional, Dict, Any
import random
import time
from app.models.requests import LessonRequest
from app.models.responses import LessonResponse, LessonMetadata, LessonBlock
from app.models.lesson import LessonPlan, GenerationContext
from app.core.skills.rag_enhanced_selector import rag_enhanced_skill_selector
from app.core.generation.enhanced_block_generator import enhanced_block_generator
from app.core.rag.context_builder import rag_context_builder
from app.services.storage_service import storage_service
from app.utils.logging import get_logger

logger = get_logger(__name__)


class TimeAwareLessonService:
    """Advanced lesson service with time awareness and intelligent scaffolding."""

    def __init__(self):
        self.skill_selector = rag_enhanced_skill_selector
        self.block_generator = enhanced_block_generator
        self.rag_builder = rag_context_builder
        self.storage_service = storage_service

    async def generate_adaptive_lesson(
        self, request: LessonRequest, user_id: Optional[str] = None
    ) -> LessonResponse:
        """Generate a lesson plan with adaptive time and scaffolding."""
        lesson_id = str(int(time.time() * 1000))
        logger.info(
            "Starting adaptive lesson generation",
            lesson_id=lesson_id,
            topic=request.topic,
            available_time=request.available_time_minutes,
        )

        try:
            # 1. Plan scaffold sequence
            preferred_scaffolds = await self._plan_scaffold_sequence(request)

            # 2. Select skills
            selected_skills = await self.skill_selector.select_skills_for_lesson(
                difficulty=request.difficulty,
                step_count=request.step_count,
                subject=request.subject,
                topic=request.topic,
                preferred_blocks=preferred_scaffolds
            )

            logger.info(
                "Skills selected",
                lesson_id=lesson_id,
                skills=[skill.name for skill in selected_skills],
            )

            # 3. Build generation context
            generation_context = await self.rag_builder.build_lesson_context(
                topic=request.topic,
                subject=request.subject,
                grade=request.grade,
                curriculum=request.curriculum,
                skills=selected_skills
            )
            generation_context.difficulty = request.difficulty

            # 4. Generate blocks
            lesson_blocks, scaffolding_summary = await self.block_generator.generate_adaptive_lesson_blocks(
                skills=selected_skills,
                context=generation_context,
                available_time_minutes=request.available_time_minutes,
                time_flexibility=request.time_flexibility
            )

            # 5. Create metadata
            lesson_metadata = self._create_time_aware_metadata(
                skills=selected_skills,
                difficulty=request.difficulty,
                scaffolding_summary=scaffolding_summary,
                available_time=request.available_time_minutes,
                adaptations_made=self._identify_adaptations(scaffolding_summary, request)
            )

            # 6. Save lesson
            if user_id:
                await self._save_adaptive_lesson_plan(
                    lesson_id, request, lesson_blocks, lesson_metadata, user_id
                )

            # 7. Build response
            lesson_response = LessonResponse(
                lesson_id=lesson_id,
                topic=request.topic,
                grade=request.grade,
                subject=request.subject,
                curriculum=request.curriculum,
                difficulty=request.difficulty,
                blocks=lesson_blocks,
                metadata=lesson_metadata
            )

            logger.info(
                "Lesson generation complete",
                lesson_id=lesson_id,
                blocks=len(lesson_blocks)
            )

            return lesson_response

        except Exception as e:
            logger.error("Lesson generation failed", error=str(e))
            raise

    async def _plan_scaffold_sequence(self, request: LessonRequest) -> List[str]:
        if request.preferred_blocks:
            return [block.value for block in request.preferred_blocks]
        return self._generate_time_aware_sequence(
            step_count=request.step_count,
            difficulty=request.difficulty,
            available_time=request.available_time_minutes,
            time_flexibility=request.time_flexibility,
            prefer_variety=request.prefer_variety
        )

    def _generate_time_aware_sequence(
        self,
        step_count: int,
        difficulty: float,
        available_time: Optional[int],
        time_flexibility: str,
        prefer_variety: bool
    ) -> List[str]:
        if available_time:
            avg_time = available_time / step_count
            if avg_time < 8 or time_flexibility == "strict":
                return ["SayIt"] * step_count
            elif avg_time < 12:
                return ["MapIt"] + ["SayIt"] * (step_count - 1)
            elif avg_time < 18:
                return self._generate_moderate_time_sequence(step_count, difficulty, prefer_variety)
        return self._generate_varied_scaffold_sequence(step_count, difficulty, prefer_variety)

    def _generate_moderate_time_sequence(self, step_count: int, difficulty: float, prefer_variety: bool) -> List[str]:
        sequence = ["MapIt"]
        if step_count > 1:
            sequence.append("SayIt")
        if step_count > 2:
            sequence.append("BuildIt" if difficulty > 0.6 else "MapIt")
        while len(sequence) < step_count:
            sequence.append("SayIt" if sequence[-1] == "MapIt" else "MapIt")
        return sequence

    def _generate_varied_scaffold_sequence(self, step_count: int, difficulty: float, prefer_variety: bool) -> List[str]:
        base = ["MapIt", "SayIt"]
        if difficulty > 0.5 and step_count >= 3:
            base.append("BuildIt")
        sequence = base[:step_count]
        while len(sequence) < step_count:
            if prefer_variety and len(sequence) >= 2 and sequence[-1] == sequence[-2]:
                sequence.append(random.choice([b for b in base if b != sequence[-1]]))
            else:
                weights = self._get_scaffold_weights(difficulty)
                sequence.append(random.choices(list(weights.keys()), list(weights.values()))[0])
        return sequence

    def _get_scaffold_weights(self, difficulty: float) -> Dict[str, float]:
        if difficulty <= 0.3:
            return {"MapIt": 0.5, "SayIt": 0.4, "BuildIt": 0.1}
        elif difficulty <= 0.5:
            return {"MapIt": 0.4, "SayIt": 0.4, "BuildIt": 0.2}
        elif difficulty <= 0.7:
            return {"MapIt": 0.3, "SayIt": 0.4, "BuildIt": 0.3}
        return {"MapIt": 0.2, "SayIt": 0.3, "BuildIt": 0.5}

    def _create_time_aware_metadata(
        self,
        skills: List[Any],
        difficulty: float,
        scaffolding_summary: Dict[str, Any],
        available_time: Optional[int],
        adaptations_made: List[str]
    ) -> LessonMetadata:
        skills_used = [skill.name for skill in skills]
        cognitive = [skill.color for skill in skills]
        return LessonMetadata(
            skills_used=skills_used,
            cognitive_progression=cognitive,
            estimated_duration=f"{scaffolding_summary['total_time_estimate']} minutes",
            difficulty_level=self._get_enhanced_difficulty_level(difficulty, scaffolding_summary, available_time),
            scaffolding_summary=scaffolding_summary,
            time_breakdown={
                "full_scaffolds": scaffolding_summary["full_scaffolds"] * 15,
                "simple_prompts": scaffolding_summary["simple_prompts"] * 5,
                "total_estimated": scaffolding_summary["total_time_estimate"]
            },
            adaptations_made=adaptations_made or []
        )

    def _get_enhanced_difficulty_level(self, difficulty: float, summary: Dict[str, Any], available_time: Optional[int]) -> str:
        base = "Developing"
        for (low, high), label in {
            (0.0, 0.3): "Foundational",
            (0.3, 0.5): "Developing",
            (0.5, 0.7): "Proficient",
            (0.7, 1.0): "Advanced",
        }.items():
            if low <= difficulty <= high:
                base = label
                break
        mods = []
        if summary["scaffold_ratio"] < 0.5:
            mods.append("Discussion-Focused")
        elif summary["scaffold_ratio"] > 0.8:
            mods.append("Activity-Rich")
        if available_time:
            mods.append("Time-Efficient" if available_time < 30 else "Extended" if available_time > 60 else "")
        return f"{base} ({', '.join(filter(None, mods))})" if mods else base

    def _identify_adaptations(self, summary: Dict[str, Any], request: LessonRequest) -> List[str]:
        adaptations = []
        if summary["simple_prompts"] > 0:
            adaptations.append(f"Converted {summary['simple_prompts']} to discussion prompts")
        if request.available_time_minutes:
            if summary["total_time_estimate"] <= request.available_time_minutes:
                adaptations.append(f"Optimized for {request.available_time_minutes}-minute slot")
            else:
                adaptations.append("Time-efficient choices used")
        if request.time_flexibility == "strict":
            adaptations.append("Strict timing enforced")
        if summary["scaffold_ratio"] < 0.3:
            adaptations.append("Emphasized discussion")
        return adaptations

    async def _save_adaptive_lesson_plan(
        self, lesson_id: str, request: LessonRequest, blocks: List[LessonBlock], metadata: LessonMetadata, user_id: str
    ):
        lesson_plan = LessonPlan(
            id=lesson_id,
            user_id=user_id,
            title=f"{request.topic} - {request.grade} {request.subject} (Time-Aware)",
            topic=request.topic,
            grade=request.grade,
            subject=request.subject,
            curriculum=request.curriculum,
            difficulty=request.difficulty,
            blocks=[block.dict() for block in blocks],
            metadata={**metadata.dict(), "generation_type": "time_aware"},
        )
        await self.storage_service.save_lesson(lesson_plan)

    async def get_lesson(self, lesson_id: str, user_id: Optional[str] = None) -> Optional[LessonResponse]:
        lesson_plan = await self.storage_service.get_lesson(lesson_id)
        if not lesson_plan or (user_id and lesson_plan.user_id != user_id):
            return None
        return self._lesson_plan_to_response(lesson_plan)

    async def get_user_lessons(self, user_id: str, limit: int = 50) -> List[LessonResponse]:
        plans = await self.storage_service.get_user_lessons(user_id, limit)
        return [self._lesson_plan_to_response(plan) for plan in plans]

    def _lesson_plan_to_response(self, lesson_plan: LessonPlan) -> LessonResponse:
        blocks = [LessonBlock(**b) if isinstance(b, dict) else b for b in lesson_plan.blocks]
        return LessonResponse(
            lesson_id=lesson_plan.id,
            topic=lesson_plan.topic,
            grade=lesson_plan.grade,
            subject=lesson_plan.subject,
            curriculum=lesson_plan.curriculum,
            difficulty=lesson_plan.difficulty,
            blocks=blocks,
            metadata=LessonMetadata(**lesson_plan.metadata),
            generated_at=lesson_plan.created_at,
        )


# Global instance
time_aware_lesson_service = TimeAwareLessonService()
