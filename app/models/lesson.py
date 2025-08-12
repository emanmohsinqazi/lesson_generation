from typing import List, Optional
from pydantic import BaseModel, field_validator
from uuid import UUID
from pydantic import  Field
class Skill(BaseModel):
    name: str
    color: str
    icon_url: Optional[str]
    category: Optional[str]
    pd_resources: Optional[List[str]] = Field(default_factory=list)
    pd_resources_pdfs: Optional[List[str]] = Field(default_factory=list)
    pd_resources_with_scores: Optional[List[dict]] = Field(default_factory=list)
    pd_resources_pdfs_with_scores: Optional[List[dict]] = Field(default_factory=list)
class SkillMetadata(BaseModel):
    supporting_question: str
    media: List[str]

class Step(BaseModel):
    title: str
    description: str
    type: str
    difficulty: float
    step_definitions: str
    complexity_level: Optional[str]
    complexity_level_description: Optional[str]
    teacher_instructions: List[dict]
    time_allocated_minutes: int
    time_rationale: Optional[str]
    skills: List[Skill]
    skill_metadata: List[SkillMetadata]
    step_order: int

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("teacher_instructions", mode="before")
    @classmethod
    def normalize_teacher_instructions(cls, v):
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("teacher_instructions must be a list.")
        return [{"text": item} if isinstance(item, str) else item for item in v]

class Lesson(BaseModel):
    user_id: UUID
    grade: str
    subject: str
    curriculum: str
    available_time_minutes: int
    organization_id: Optional[str] = None
    program: Optional[str]
    learning_objective: Optional[str]
    topic: Optional[str]
    lesson_generation_count: Optional[int] = 1
    lesson_id: Optional[UUID] = None
    lesson_title: Optional[str]
    lesson_no: Optional[int] = 1
    steps: List[Step] = []
    pd_resources: Optional[List[str]] = []  

    @field_validator("topic", mode="before")
    @classmethod
    def normalize_topic(cls, v):
        if isinstance(v, str):
            return v.strip().lower()
        return v
