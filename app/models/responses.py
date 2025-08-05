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


class BlockType(str, Enum):
    MAP_IT = "MapIt"
    SAY_IT = "SayIt"
    BUILD_IT = "BuildIt"
    PROMPT = "Prompt"


class SkillMetadata(BaseModel):
    name: str
    color: SkillColor
    icon_url: str
    category: str


class ResourceLink(BaseModel):
    type: str  # "pdf", "video", "image", etc.
    name: str
    description: Optional[str] = None
    url: str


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

    skill: SkillMetadata
    supporting_question: str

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


class LessonResponse(BaseModel):
    lesson_id: str
    lesson_title: str                   
    lesson_no: int                      
    topic: str
    grade: str
    subject: str
    curriculum: str
    program: str
    difficulty: float

    blocks: List[LessonBlock]
    metadata: LessonMetadata

    learning_objective: Optional[str] = None
    scaffolds: List[Dict[str, Any]] = []
    scaffold_resources: Optional[List[ScaffoldResource]] = []
    pd_resources: List[str] = []
    generated_at: datetime = Field(default_factory=datetime.utcnow)
