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
        self._jinja_env = Environment(loader=FileSystemLoader(str(self.templates_path.parent)))
        self._load_templates()

    def _load_templates(self):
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
        rag_context: str = None,
        resource_file_name: str = None
    ) -> str:
        try:
            template_text = self._get_template(skill.block_type, skill.name)
            template = Template(template_text)

            curriculum_context = rag_context or context.curriculum_context or "No specific curriculum context available."
            if resource_file_name:
                curriculum_context += f"\n\nA relevant resource was retrieved: {resource_file_name}. If useful, include it in the 'scaffolds' field of the output."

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
                'curriculum_context': curriculum_context,
                'difficulty_text': self._get_difficulty_text(context.difficulty)
            }

            if skill.media_suggestion:
                template_vars['media_suggestion'] = skill.media_suggestion

            prompt = template.render(**template_vars)

            # Add JSON schema instruction at the end
            schema_instruction = self._get_schema_instruction(skill.block_type)
            return f"{prompt}\n\n{schema_instruction}"

        except Exception as e:
            logger.error("Error building prompt", error=str(e), skill=skill.name)
            raise ValidationError(f"Failed to build prompt: {str(e)}")

    def _get_template(self, block_type: str, skill_name: str) -> str:
        try:
            if block_type in self._templates_data and skill_name in self._templates_data[block_type]:
                return self._templates_data[block_type][skill_name]['template']

            # Fallback generic template with 3 teacher instructions
            generic_templates = {
                'MapIt': """Create a MapIt activity for {{grade}} students learning about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on sorting, ranking, or connecting ideas.

Return ONLY valid JSON with:
- title, description
- steps (at least 3)
- supporting_question
- teacher_instructions: 3 short, helpful instructions for teachers
- scaffolds (if relevant)""",

                'SayIt': """Create a SayIt discussion activity for {{grade}} students about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on speaking and discussion.

Return ONLY valid JSON with:
- title, description
- steps (at least 3)
- supporting_question
- teacher_instructions: 3 specific teaching tips
- scaffolds (if relevant)""",

                'BuildIt': """Create a BuildIt hands-on activity for {{grade}} students about {{topic}} in {{subject}}.

Use the thinking skill '{{skill_name}}' - {{skill_description}}.

Curriculum Context:
{{curriculum_context}}

Focus on building or creating.

Return ONLY valid JSON with:
- title, description
- steps (at least 3)
- supporting_question
- teacher_instructions: 3 concise suggestions to support facilitation
- scaffolds (if applicable)"""
            }

            if block_type in generic_templates:
                return generic_templates[block_type]

            raise ValidationError(f"No template found for block type: {block_type}")

        except Exception as e:
            logger.error("Error getting template", error=str(e))
            raise

    def _get_difficulty_text(self, difficulty: float) -> str:
        if difficulty <= 0.3:
            return "simple and foundational"
        elif difficulty <= 0.5:
            return "moderate complexity"
        elif difficulty <= 0.7:
            return "challenging but achievable"
        else:
            return "advanced and complex"

    def _get_schema_instruction(self, block_type: str) -> str:
        base_schema = """
IMPORTANT: Return ONLY valid JSON:
{
  "title": "Title here",
  "description": "Activity description",
  "steps": ["Step 1", "Step 2", "Step 3"],
  "supporting_question": "Open-ended question",
  "teacher_instructions": [
    "Tip 1",
    "Tip 2",
    "Tip 3"
  ],
  "scaffolds": [
    {
      "file_name": "filename.pdf",
      "file_path": "/path/to/resource",
      "content": "Short preview or summary",
      "scaffold_type": "sayit | mapit | buildit",
      "skill_name": "Identify"
    }
  ]
}"""

        if block_type == "SayIt":
            return base_schema.replace("}", ',\n  "sentence_starters": ["Starter 1", "Starter 2"]\n}')
        elif block_type == "BuildIt":
            return base_schema.replace("}", ',\n  "materials": ["Material 1", "Material 2"]\n}')
        else:
            return base_schema

    def validate_prompt_output(self, output: str) -> Dict[str, Any]:
        try:
            parsed = json.loads(output)
            required_fields = ['title', 'description', 'steps', 'supporting_question', 'teacher_instructions']
            for field in required_fields:
                if field not in parsed:
                    raise ValidationError(f"Missing required field: {field}")
            if not isinstance(parsed['steps'], list) or len(parsed['steps']) < 2:
                raise ValidationError("Steps must be a list with at least 2 items")
            if not isinstance(parsed['teacher_instructions'], list) or len(parsed['teacher_instructions']) < 3:
                raise ValidationError("Must include 3 teacher instructions")
            return parsed
        except json.JSONDecodeError as e:
            logger.error("Invalid JSON output", error=str(e))
            raise ValidationError(f"Invalid JSON output: {str(e)}")


prompt_builder = PromptBuilder()
