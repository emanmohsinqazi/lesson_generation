import json
from typing import Dict, Any
from pathlib import Path
from jinja2 import Template, Environment, FileSystemLoader
from app.models.lesson import SkillSpec, GenerationContext
from app.utils.exceptions import ValidationError
from app.utils.logging import get_logger

logger = get_logger(__name__)


class PromptBuilder:
    """Builds contextualized prompts for LLM generation."""

    def __init__(self, templates_path: str = None):
        if templates_path is None:
            templates_path = Path(__file__).parent.parent.parent.parent / "data" / "prompts"

        self.templates_path = Path(templates_path)
        self._templates_data = None
        self._jinja_env = Environment(
            loader=FileSystemLoader(str(self.templates_path.parent))
        )
        self._load_templates()

    def _load_templates(self):
        """Load prompt templates from JSON file."""
        try:
            templates_file = self.templates_path / "base_templates.json"
            with open(templates_file, 'r') as f:
                self._templates_data = json.load(f)
            logger.info("Prompt templates loaded successfully.")
        except Exception as e:
            logger.error("Failed to load prompt templates", error=str(e))
            raise ValidationError(f"Failed to load prompt templates: {str(e)}")

    def build_block_prompt(
        self,
        skill: SkillSpec,
        context: GenerationContext,
        rag_context: str = None
    ) -> str:
        """
        Build a complete prompt for generating a lesson block.
        """
        try:
            template_text = self._get_template(skill.block_type, skill.name)
            template = Template(template_text)

            template_vars = {
                'grade': context.grade,
                'subject': context.subject,
                'topic': context.topic,
                'curriculum': context.curriculum,
                'skill_name': skill.name,
                'skill_description': skill.description,
                'skill_color': skill.color,
                'block_type': skill.block_type,
                'example_question': skill.example_question,
                'curriculum_context': rag_context or context.curriculum_context or "No specific curriculum context available.",
                'difficulty_text': self._get_difficulty_text(context.difficulty)
            }

            if skill.media_suggestion:
                template_vars['media_suggestion'] = skill.media_suggestion

            prompt = template.render(**template_vars)

            # Add JSON schema instruction at the end
            schema_instruction = self._get_schema_instruction(skill.block_type)
            complete_prompt = f"{prompt}\n\n{schema_instruction}"

            logger.debug(
                "Prompt built successfully",
                skill=skill.name,
                block_type=skill.block_type,
                prompt_length=len(complete_prompt)
            )

            return complete_prompt

        except Exception as e:
            logger.error("Error building prompt", error=str(e), skill=skill.name)
            raise ValidationError(f"Failed to build prompt: {str(e)}")

    def _get_template(self, block_type: str, skill_name: str) -> str:
        """Return template for given block type and skill name, or fallback."""
        try:
            if block_type in self._templates_data and skill_name in self._templates_data[block_type]:
                return self._templates_data[block_type][skill_name]['template']

            generic_templates = {
                'MapIt': """Create a MapIt activity for {{grade}} students learning about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on sorting, ranking, or connecting ideas.

Return JSON:
- title
- description
- steps
- supporting_question""",

                'SayIt': """Create a SayIt discussion activity for {{grade}} students about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on speaking and discussion.

Return JSON:
- title
- description
- steps
- supporting_question
- sentence_starters""",

                'BuildIt': """Create a BuildIt hands-on activity for {{grade}} students about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on building or creating.

Return JSON:
- title
- description
- steps
- supporting_question
- materials"""
            }

            if block_type in generic_templates:
                return generic_templates[block_type]

            raise ValidationError(f"No template found for block type: {block_type}")

        except Exception as e:
            logger.error("Error getting template", error=str(e))
            raise

    def _get_difficulty_text(self, difficulty: float) -> str:
        """Difficulty level description."""
        if difficulty <= 0.3:
            return "simple and foundational"
        elif difficulty <= 0.5:
            return "moderate complexity"
        elif difficulty <= 0.7:
            return "challenging but achievable"
        else:
            return "advanced and complex"

    def _get_schema_instruction(self, block_type: str) -> str:
        """Return JSON output schema instruction."""
        base_schema = """
IMPORTANT: Return ONLY valid JSON:
{
  "title": "Title here",
  "description": "Activity description",
  "steps": ["Step 1", "Step 2", "Step 3"],
  "supporting_question": "Open-ended question"
}"""

        if block_type == "SayIt":
            return base_schema.replace("}", ',\n  "sentence_starters": ["Starter 1", "Starter 2"]\n}')
        elif block_type == "BuildIt":
            return base_schema.replace("}", ',\n  "materials": ["Material 1", "Material 2"]\n}')
        else:
            return base_schema

    def validate_prompt_output(self, output: str) -> Dict[str, Any]:
        """Check that LLM output matches expected JSON format."""
        try:
            parsed = json.loads(output)
            required_fields = ['title', 'description', 'steps', 'supporting_question']
            for field in required_fields:
                if field not in parsed:
                    raise ValidationError(f"Missing required field: {field}")
            if not isinstance(parsed['steps'], list) or len(parsed['steps']) < 2:
                raise ValidationError("Steps must be a list with at least 2 items")
            return parsed
        except json.JSONDecodeError as e:
            logger.error("Invalid JSON output", error=str(e))
            raise ValidationError(f"Invalid JSON output: {str(e)}")


# Singleton export
prompt_builder = PromptBuilder()
