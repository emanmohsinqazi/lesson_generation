from pydantic import BaseModel, field_validator
from typing import Optional, Any, List


class Step(BaseModel):
    step_id: Optional[str]
    lesson_id: str
    title: str
    difficulty: Optional[float]
    description: Optional[str]
    step_definitions: List[dict]
    type: str
    complexity_level: Optional[str]
    time_allocated_minutes: Optional[int]
    complexity_level_description: Optional[str]
    teacher_instructions: Optional[List[dict]]
    time_rationale: Optional[str]
    step_order: Optional[int]

    @field_validator("step_definitions", mode="before")
    @classmethod
    def normalize_step_definitions(cls, v):
        if not isinstance(v, list):
            raise ValueError("step_definitions must be a list.")
        return [{"text": item} if isinstance(item, str) else item for item in v]

    @field_validator("teacher_instructions", mode="before")
    @classmethod
    def normalize_teacher_instructions(cls, v):
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("teacher_instructions must be a list.")
        return [{"text": item} if isinstance(item, str) else item for item in v]
