# from pydantic import BaseModel, Field
# from typing import List, Optional, Dict, Any
# from datetime import datetime
# from enum import Enum


# class HealthResponse(BaseModel):
#     status: str
#     timestamp: datetime = Field(default_factory=datetime.utcnow)
#     version: str = "1.0.0"


# class SkillColor(str, Enum):
#     GREEN = "Green"
#     BLUE = "Blue"
#     YELLOW = "Yellow"
#     ORANGE = "Orange"
#     RED = "Red"


# class BlockType(str, Enum):
#     MAP_IT = "MapIt"
#     SAY_IT = "SayIt"
#     BUILD_IT = "BuildIt"
#     PROMPT = "Prompt"


# class SkillMetadata(BaseModel):
#     name: str
#     color: SkillColor
#     icon_url: str
#     category: str
#     pd_resources: Optional[List[str]] = Field(default_factory=list)
#     pd_resources_pdfs: Optional[List[str]] = Field(default_factory=list)
#     pd_resources_with_scores: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
#     pd_resources_pdfs_with_scores: Optional[List[Dict[str, Any]]] = Field(default_factory=list)



# class ResourceLink(BaseModel):
#     type: str 
#     name: str
#     description: Optional[str] = None
#     url: str


# class LessonKeyword(BaseModel):
#     keyword: str
#     definition: str


# class ScaffoldResource(BaseModel):
#     id: str
#     content: str
#     content_type: str
#     file_name: str
#     file_path: str
#     scaffold_type: str
#     skill_name: str
#     score: float


# class LessonBlock(BaseModel):
#     id: str
#     type: BlockType
#     title: str
#     description: str
#     step_definition: str
#     skill: SkillMetadata
#     supporting_question: str
#     complexity_level: str
#     complexity_level_description: Optional[str] = None
#     teacher_instructions: List[str]
#     time_allocated_minutes: int
#     time_rationale: Optional[str] = ""
#     media: Optional[List[str]] = []
#     difficulty: Optional[float] = None
#     step_no: Optional[int] = None  


# class LessonMetadata(BaseModel):
#     skills_used: List[str]
#     cognitive_progression: List[str]
#     estimated_duration: str
#     difficulty_level: str
#     scaffolding_summary: Optional[Dict[str, Any]] = None
#     time_breakdown: Optional[Dict[str, Any]] = None
#     adaptations_made: Optional[List[str]] = None
# class Keyword(BaseModel):
#     word: str
#     definition: str
# class LessonResponse(BaseModel):
#     lesson_id: str
#     lesson_title: Optional[str]
#     lesson_no: int
#     topic: str
#     user_id: str
#     grade: str
#     subject: str
#     organization_id: Optional[str]
#     curriculum: Optional[str]
#     available_time_minutes: Optional[int]
#     program: Optional[str]
#     learning_objective: Optional[str]
#     lesson_generation_count: int
#     steps: List[Dict[str, Any]]
#     pd_resources: List[str] = Field(default_factory=list)
#     pd_resources_pdfs: List[str] = Field(default_factory=list)
#     pd_resources_with_scores: List[Dict[str, Any]] = Field(default_factory=list)
#     pd_resources_pdfs_with_scores: List[Dict[str, Any]] = Field(default_factory=list)
#     keywords: List[Keyword] = Field(default_factory=list)

#     generated_at: datetime = Field(default_factory=datetime.utcnow)
# Updated models/responses.py

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    version: str = "1.0.0"


class SkillColor(str, Enum):
    GREEN = "Green"
    BLUE = "Blue"
    YELLOW = "Yellow"
    ORANGE = "Orange"
    RED = "Red"

class YouTubeVideo(BaseModel):
    id: str
    title: str
    url: str
    score: Optional[float] = None
class BlockType(str, Enum):
    MAP_IT = "MapIt"
    SAY_IT = "SayIt"
    BUILD_IT = "BuildIt"
    PROMPT = "Prompt"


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


class SkillMetadata(BaseModel):
    name: str
    color: SkillColor
    icon_url: Optional[str] = None
    category: Optional[str] = None
    pd_resources: Optional[PDResources] = Field(default_factory=PDResources)


class ResourceLink(BaseModel):
    type: str
    name: str
    description: Optional[str] = None
    url: str


class LessonKeyword(BaseModel):
    keyword: str
    definition: str


class ScaffoldResource(BaseModel):
    id: str
    content: str
    content_type: str
    file_name: str
    file_path: str
    scaffold_type: str
    skill_name: str
    score: float


class LessonBlock(BaseModel):
    id: str
    type: BlockType
    title: str
    description: str
    step_definition: str
    step_objective: str = ""  # Make it required with default empty string
    skill: SkillMetadata
    supporting_question: Optional[str] = None
    complexity_level: str
    complexity_level_description: Optional[str] = None
    teacher_instructions: List[str]
    time_allocated_minutes: int
    time_rationale: Optional[str] = ""
    media: Optional[List[str]] = []
    difficulty: Optional[float] = None
    step_no: Optional[int] = None


class LessonMetadata(BaseModel):
    skills_used: List[str]
    cognitive_progression: List[str]
    estimated_duration: str
    difficulty_level: str
    scaffolding_summary: Optional[Dict[str, Any]] = None
    time_breakdown: Optional[Dict[str, Any]] = None
    adaptations_made: Optional[List[str]] = None


class Keyword(BaseModel):
    word: str
    definition: str
    part_of_speech: str = "unknown"


class LessonResponse(BaseModel):
    lesson_id: str
    lesson_title: Optional[str]
    lesson_no: int
    topic: str
    user_id: str
    grade: str
    subject: str
    organization_id: Optional[str]
    curriculum: Optional[str]
    available_time_minutes: Optional[int]
    program: Optional[str]
    learning_objective: Optional[str]
    lesson_generation_count: int
    steps: List[Dict[str, Any]]  # Each step dict should include step_objective
    pd_resources: PDResources = Field(default_factory=PDResources)
    youtube_links: List[YouTubeVideo] = Field(default_factory=list)
    keywords: List[Keyword] = Field(default_factory=list)
    badge_objectives: Optional[List[Dict]] = None
    thinking_lens: Optional[str] = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)