from pydantic import BaseModel
from typing import Optional, Any

class SkillMetadata(BaseModel):
    metadata_id: Optional[str]
    lesson_id: str
    step_id: str
    supporting_question: Optional[str]
    media: Optional[Any]
