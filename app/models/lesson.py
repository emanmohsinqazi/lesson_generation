
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, field_validator, Field
from uuid import UUID


class Skill(BaseModel):
    name: str
    color: str
    icon_url: Optional[str] = None
    category: Optional[str] = None
    skill_id: Optional[str] = None


class SkillMetadata(BaseModel):
    """UPDATED: For lesson steps - supports both old and new formats"""
    supporting_questions: List[str] = Field(default_factory=list)  # NEW - primary field
    supporting_question: Optional[str] = None  # OLD - kept for backward compatibility
    media: List[str] = Field(default_factory=list)
    metadata_id: Optional[str] = None
    
    @field_validator("supporting_questions", mode="before")
    @classmethod
    def ensure_supporting_questions_list(cls, v, info):
        """Convert single question to list for backward compatibility"""
        if v is None or (isinstance(v, list) and len(v) == 0):
            # Try to get from supporting_question if available
            if hasattr(info, 'data') and info.data:
                single_question = info.data.get('supporting_question')
                if single_question:
                    return [single_question]
            return []
        if isinstance(v, str):
            return [v]
        return v


class Step(BaseModel):
    title: str
    description: Optional[str] = None
    type: str
    difficulty: Optional[float] = None
    step_definitions: List[Dict[str, Any]] = Field(default_factory=list)
    step_objective: Optional[str] = None 
    step_id: Optional[str] = None
    complexity_level: Optional[str] = None
    complexity_level_description: Optional[str] = None
    teacher_instructions: List[Dict[str, Any]] = Field(default_factory=list)
    time_allocated_minutes: Optional[int] = None
    time_rationale: Optional[str] = None
    skills: List[Skill] = Field(default_factory=list)
    skill_metadata: List[SkillMetadata] = Field(default_factory=list)
    step_order: Optional[int] = None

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
    program: Optional[str] = None
    learning_objective: Optional[str] = None
    topic: Optional[str] = None
    lesson_generation_count: Optional[int] = 1
    lesson_id: Optional[UUID] = None
    lesson_title: Optional[str] = None
    lesson_no: Optional[int] = 1
    thinking_lens: Optional[str] = None
    steps: List[Step] = Field(default_factory=list)
    pd_resources: Optional[PDResources] = None
    youtube_links: List[YouTubeVideo] = Field(default_factory=list)
    badge_objectives: List[Dict[str, Any]] = Field(default_factory=list)
    keywords: List[Keyword] = Field(default_factory=list)  
    
    @field_validator("topic", mode="before")
    @classmethod
    def normalize_topic(cls, v):
        return v.strip().lower() if isinstance(v, str) else v
