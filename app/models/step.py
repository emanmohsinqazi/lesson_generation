
from pydantic import BaseModel, field_validator, Field
from typing import Optional, List, Dict, Any
from app.models.skill import Skill
from app.models.skill_metadata import SkillMetadata
import uuid
class Step(BaseModel):
    step_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    lesson_id: str
    title: str
    difficulty: Optional[float]
    description: Optional[str]

    # Make optional, default empty list
    step_definitions: Optional[List[Dict[str, Any]]] = []
    step_objective: Optional[str] = None 
    type: str
    complexity_level: Optional[str]
    time_allocated_minutes: Optional[int]
    complexity_level_description: Optional[str]
    teacher_instructions: List[Dict[str, Any]] = []
    time_rationale: Optional[str]
    step_order: Optional[int]
    skills: Optional[List[Skill]] = []                  # <- add this
    skill_metadata: Optional[List[SkillMetadata]] = []  # <- add this

    @field_validator("step_definitions", mode="before")
    @classmethod
    def normalize_step_definitions(cls, v, values):
        
        if v is None and "step_definition" in values:
            return [{"text": values["step_definition"]}]
        if isinstance(v, str) and v.strip():
            return [{"text": v}]
        if isinstance(v, list):
            return [{"text": item} if isinstance(item, str) else item for item in v]
        return []
