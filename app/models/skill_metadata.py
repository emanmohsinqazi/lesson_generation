
from pydantic import BaseModel, field_validator
from typing import Optional, Any, List


class SkillMetadata(BaseModel):
    """UPDATED: Database model for skill_metadata table"""
    metadata_id: Optional[str] = None
    lesson_id: str
    step_id: str
    supporting_questions: Optional[List[str]] = None  # NEW - primary field
    supporting_question: Optional[str] = None  # OLD - for backward compatibility
    media: Optional[Any] = None
    
    @field_validator("supporting_questions", mode="before")
    @classmethod
    def handle_supporting_questions(cls, v, info):
        """Ensure supporting_questions is always a list"""
        if v is None:
            # Check if we have old supporting_question field
            if hasattr(info, 'data') and info.data:
                single = info.data.get('supporting_question')
                if single:
                    return [single]
            return []
        if isinstance(v, str):
            return [v]
        return v