import uuid
import random
from typing import Dict, Any, List
from app.models.lesson import SkillSpec, GenerationContext
from app.models.responses import LessonBlock, SkillMetadata, ResourceLink
from app.core.generation.prompt_builder import prompt_builder
from app.core.generation.llm_client import llm_service
from app.core.rag.context_builder import rag_context_builder
from app.utils.exceptions import LLMGenerationError, ValidationError
from app.utils.logging import get_logger
from app.core.rag.scaffold_retriever import scaffold_retriever

logger = get_logger(__name__)

COLOR_SKILLS = {
    "Green": ["eliminate", "extract", "identify", "retrieve"],
    "Blue": ["categorise", "compare", "connect", "rank", "sequence"],
    "Yellow": ["amplify", "exemplify", "explain", "validate", "verify"],
    "Orange": ["adjective", "adverbs", "conjunction", "prepositions", "target vocabulary", "verbs"],
    "Red": ["combine", "complete", "designate", "elaborate", "generalise",
            "generate questions", "hypothesis", "imagine", "infer", "integrate",
            "judge", "new perspective", "summarize"]
}


class BlockGenerator:
    """Generates lesson blocks using LLM + RAG."""

    def __init__(self):
        self.prompt_builder = prompt_builder
        self.llm_service = llm_service
        self.rag_builder = rag_context_builder

    async def generate_block(
        self,
        skill: SkillSpec,
        context: GenerationContext,
        sequence_order: int = 0
    ) -> LessonBlock:
        """Generate a single lesson block using LLM + scaffold resources."""
        try:
            logger.info("Generating block", skill=skill.name, block_type=skill.block_type)

            
            scaffold_resources = await scaffold_retriever.retrieve_scaffold_resources(
                scaffold_type=verified_skill.block_type,
                skill_name=verified_skill.name,
                topic=context.topic,
                top_k=2
            )

            rag_context = await self.rag_builder.build_block_context(skill, context)

            if scaffold_resources["pdfs"]:
                resource_hints = "\n\nAvailable resources:\n"
                for pdf in scaffold_resources["pdfs"]:
                    resource_hints += f"- {pdf['name']}: {pdf['content_preview'][:100]}...\n"
                rag_context += resource_hints

            prompt = self.prompt_builder.build_block_prompt(
                skill=verified_skill,
                context=context,
                rag_context=rag_context
            )

            complexity = self._determine_complexity(context.difficulty, skill.color)

            llm_result = await self.llm_service.generate_lesson_block(
                prompt=prompt,
                complexity=complexity
            )

            content = llm_result["content"]
            self._validate_generated_content(content, skill.block_type)

            return self._build_enhanced_lesson_block(
                generated_content=content,
                skill=skill,
                llm_metadata=llm_result,
                scaffold_resources=scaffold_resources
            )

        except Exception as e:
            logger.error("Error generating block", error=str(e), skill=skill.name)
            raise LLMGenerationError(f"Failed for {skill.name}: {str(e)}")

    async def generate_multiple_blocks(
        self,
        skills: List[SkillSpec],
        context: GenerationContext
    ) -> List[LessonBlock]:
        """Generate multiple blocks using provided skills list."""

        blocks = []
        for index, skill in enumerate(skills):
            block = await self.generate_block(skill, context, sequence_order=index)
            blocks.append(block)

        return blocks

    def _build_enhanced_lesson_block(
        self,
        generated_content: Dict[str, Any],
        skill: SkillSpec,
        llm_metadata: Dict[str, Any],
        scaffold_resources: Dict[str, Any]
    ) -> LessonBlock:
        """Build final LessonBlock with scaffolds & metadata."""

        skill_metadata = SkillMetadata(
            name=skill.name,
            color=skill.color,
            icon_url=skill.icon_url,
            category=self._get_category_name(skill.color)
        )

        block_id = f"block-{str(uuid.uuid4())[:8]}"

        media = []
        if scaffold_resources.get("image"):
            media.append(scaffold_resources["image"])
        elif skill.media_suggestion:
            media.append(f"https://cdn.structural-learning.com/templates/{skill.media_suggestion}")

        from app.core.skills.enhanced_metadata import enhanced_skill_metadata
        complexity_level = generated_content.get('complexity_level', 'thinking_harder')
        complexity_display_name = enhanced_skill_metadata.get_cognitive_level_display_name(complexity_level)

        lesson_block = LessonBlock(
            id=block_id,
            type=skill.block_type,
            title=generated_content['title'].strip(),
            description=generated_content['description'].strip(),
            steps=[step.strip() for step in generated_content['steps']],
            skill=skill_metadata,
            supporting_question=generated_content['supporting_question'].strip(),
            complexity_level=complexity_level,
            complexity_display_name=complexity_display_name,
            media=media
        )

        if 'sentence_starters' in generated_content:
            lesson_block.sentence_starters = generated_content['sentence_starters']

        if 'materials' in generated_content:
            lesson_block.materials = generated_content['materials']

        if 'target_words' in generated_content:
            lesson_block.target_words = generated_content['target_words']

        if 'criteria' in generated_content:
            lesson_block.criteria = generated_content['criteria']

        resource_links = []
        for pdf in scaffold_resources.get("pdfs", []):
            resource_links.append(ResourceLink(
                type="pdf",
                name=pdf.get("name", "Resource"),
                description=f"{skill.block_type} resource for {skill.name}",
                url=pdf.get("url", "")
            ))

        if scaffold_resources.get("video"):
            resource_links.append(ResourceLink(
                type="video",
                name=f"{skill.name} {skill.block_type} Tutorial",
                description=f"How to use {skill.name}",
                url=scaffold_resources.get("video")
            ))

        lesson_block.resources = resource_links
        return lesson_block

    def _determine_complexity(self, difficulty: float, color: str) -> str:
        if color == "Red" and difficulty > 0.7:
            return "advanced"
        if difficulty <= 0.3:
            return "simple"
        return "standard"

    def _pick_color(self, difficulty: float) -> str:
        if difficulty < 0.2:
            return "Green"
        elif difficulty < 0.4:
            return "Blue"
        elif difficulty < 0.6:
            return "Yellow"
        elif difficulty < 0.8:
            return "Orange"
        return "Red"

    def _get_category_name(self, color: str) -> str:
        return {
            "Green": "Getting Started",
            "Blue": "Organizing Ideas",
            "Yellow": "Critical Thinking",
            "Orange": "Communicating Understanding",
            "Red": "Applying Knowledge"
        }.get(color, color)

    def _validate_generated_content(self, content: Dict[str, Any], block_type: str):
        required_fields = ['title', 'description', 'steps', 'supporting_question']
        for field in required_fields:
            if field not in content:
                raise ValidationError(f"Missing: {field}")
        if not isinstance(content['steps'], list) or len(content['steps']) < 2:
            raise ValidationError("Steps must be list of 2+ items")



block_generator = BlockGenerator()