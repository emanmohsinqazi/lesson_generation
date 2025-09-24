# from typing import List, Optional, Dict, Any
# from pydantic import BaseModel, field_validator, Field
# from uuid import UUID


# class Skill(BaseModel):
#     name: str
#     color: str
#     icon_url: Optional[str]
#     category: Optional[str]
#     skill_id: Optional[str] = None


# class SkillMetadata(BaseModel):
#     supporting_question: str
#     media: List[str]
#     metadata_id: Optional[str] = None

# class Step(BaseModel):
#     title: str
#     description: Optional[str]
#     type: str
#     difficulty: Optional[float]
#     step_definitions: List[Dict[str, Any]] = Field(default_factory=list)
#     step_id: str = None 
#     complexity_level: Optional[str]
#     complexity_level_description: Optional[str]
#     teacher_instructions: List[Dict[str, Any]] = Field(default_factory=list)
#     time_allocated_minutes: Optional[int]
#     time_rationale: Optional[str]
#     skills: List[Skill] = Field(default_factory=list)
#     skill_metadata: List[SkillMetadata] = Field(default_factory=list)
#     step_order: Optional[int]

#     @field_validator("step_definitions", mode="before")
#     @classmethod
#     def normalize_step_definitions(cls, v):
#         if v is None:
#             return []
#         if isinstance(v, str) and v.strip():
#             return [{"text": v}]
#         if isinstance(v, list):
#             return [{"text": item} if isinstance(item, str) else item for item in v]
#         return []

#     @field_validator("teacher_instructions", mode="before")
#     @classmethod
#     def normalize_teacher_instructions(cls, v):
#         if v is None:
#             return []
#         if isinstance(v, list):
#             return [{"text": item} if isinstance(item, str) else item for item in v]
#         raise ValueError("teacher_instructions must be a list")


# class Lesson(BaseModel):
#     user_id: UUID
#     grade: str
#     subject: str
#     curriculum: str
#     available_time_minutes: int
#     organization_id: Optional[str] = None
#     program: Optional[str]
#     learning_objective: Optional[str]
#     topic: Optional[str]
#     lesson_generation_count: Optional[int] = 1
#     lesson_id: Optional[UUID] = None
#     lesson_title: Optional[str]
#     lesson_no: Optional[int] = 1
#     steps: List[Step] = Field(default_factory=list)
#     pd_resources: Optional[List[str]] = Field(default=None)
#     pd_resources_pdfs: Optional[List[str]] = Field(default=None)
#     pd_resources_with_scores: Optional[List[Dict[str, Any]]] = Field(default=None)
#     pd_resources_pdfs_with_scores: Optional[List[Dict[str, Any]]] = Field(default=None)

#     keywords: List[Dict[str, Any]] = Field(default_factory=list)

#     @field_validator("topic", mode="before")
#     @classmethod
#     def normalize_topic(cls, v):
#         return v.strip().lower() if isinstance(v, str) else v
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, field_validator, Field
from uuid import UUID


class Skill(BaseModel):
    name: str
    color: str
    icon_url: Optional[str]
    category: Optional[str]
    skill_id: Optional[str] = None


class SkillMetadata(BaseModel):
    supporting_question: str
    media: List[str]
    metadata_id: Optional[str] = None


class Step(BaseModel):
    title: str
    description: Optional[str]
    type: str
    difficulty: Optional[float]
    step_definitions: List[Dict[str, Any]] = Field(default_factory=list)
    step_objective: Optional[str] = None 
    step_id: str = None
    complexity_level: Optional[str]
    complexity_level_description: Optional[str]
    teacher_instructions: List[Dict[str, Any]] = Field(default_factory=list)
    time_allocated_minutes: Optional[int]
    time_rationale: Optional[str]
    skills: List[Skill] = Field(default_factory=list)
    skill_metadata: List[SkillMetadata] = Field(default_factory=list)
    step_order: Optional[int]

    @field_validator("step_definitions", mode="before")
    @classmethod
    def normalize_step_definitions(cls, v):
        if v is None:
            return []
        if isinstance(v, str) and v.strip():
            return [{"text": v}]
        if isinstance(v, list):
            return [{"text": item} if isinstance(item, str) else item for item in v]
        return []

    @field_validator("teacher_instructions", mode="before")
    @classmethod
    def normalize_teacher_instructions(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return [{"text": item} if isinstance(item, str) else item for item in v]
        raise ValueError("teacher_instructions must be a list")


class Keyword(BaseModel):
    """Keyword structure with word, definition, and part of speech"""
    word: str
    definition: Optional[str] = None
    part_of_speech: str = "unknown"
class PDResources(BaseModel):
    """PD resources structure with all 8 custom fields"""
    pd_resource_pdf_url: Optional[str] = None
    pd_resource_pdf_score: Optional[float] = None
    pd_resource_pdf_file_name: Optional[str] = None
    pd_resource_pdf_description: Optional[str] = None

    pd_resource_img_url: Optional[str] = None
    pd_resource_img_score: Optional[float] = None
    pd_resource_img_file_name: Optional[str] = None
    pd_resource_img_description: Optional[str] = None
class YouTubeVideo(BaseModel):
    id: str
    title: str
    url: str
    score: Optional[float] = None
    

class Lesson(BaseModel):
    user_id: str 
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
    thinking_lens: Optional[str] = None
    steps: List[Step] = Field(default_factory=list)
    pd_resources: Optional[PDResources] = None
    youtube_links: List[YouTubeVideo] = Field(default_factory=list)
    badge_objectives: List[Dict[str, Any]] = []
    keywords: List[Keyword] = Field(default_factory=list)  
    @field_validator("topic", mode="before")
    @classmethod
    def normalize_topic(cls, v):
        return v.strip().lower() if isinstance(v, str) else v
