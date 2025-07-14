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

# class ResourceLink(BaseModel):
#     """Link to a supporting resource"""
#     type: str  # "pdf", "video", "image", etc.
#     name: str
#     description: Optional[str] = None
#     url: str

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
#     steps: List[str]
#     skill: SkillMetadata
#     supporting_question: str

#     complexity_level: str  # e.g., "Getting Started", "Thinking Harder", etc.
#     complexity_level_description: Optional[str] = None  

#     teacher_instructions: List[str]

#     media: Optional[List[str]] = []
#     sentence_starters: Optional[List[str]] = []
#     materials: Optional[List[str]] = []
#     target_words: Optional[List[str]] = []
#     criteria: Optional[List[str]] = []
#     resources: Optional[List[ResourceLink]] = []
#     interaction_type: Optional[str] = None
#     follow_up_questions: Optional[List[str]] = []
#     success_indicators: Optional[List[str]] = []

# class LessonMetadata(BaseModel):
#     skills_used: List[str]
#     cognitive_progression: List[str]
#     estimated_duration: str
#     difficulty_level: str
#     scaffolding_summary: Optional[Dict[str, Any]] = None
#     time_breakdown: Optional[Dict[str, Any]] = None
#     adaptations_made: Optional[List[str]] = None

# class LessonResponse(BaseModel):
#     lesson_id: str
#     topic: str
#     grade: str
#     subject: str
#     curriculum: str
#     difficulty: float
#     blocks: List[LessonBlock]
#     metadata: LessonMetadata
#     generated_at: datetime = Field(default_factory=datetime.utcnow)

#     #  These fields are now explicitly included for scaffold info
#     scaffolds: List[Dict[str, Any]] = []
#     scaffold_resources: Optional[List[ScaffoldResource]] = []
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

    step_definition: List[str]  #  match your transform: detailed steps

    skill: SkillMetadata
    supporting_question: str

    complexity_level: str
    complexity_level_description: Optional[str] = None

    teacher_instructions: List[str]

    time_allocated_minutes: int
    time_rationale: Optional[str] = ""

    media: Optional[List[str]] = []

    # These are not present in your transform output, so they’re safe to remove or keep empty.
    sentence_starters: Optional[List[str]] = []
    materials: Optional[List[str]] = []
    target_words: Optional[List[str]] = []
    criteria: Optional[List[str]] = []
    resources: Optional[List[ResourceLink]] = []
    interaction_type: Optional[str] = None
    follow_up_questions: Optional[List[str]] = []
    success_indicators: Optional[List[str]] = []


class LessonMetadata(BaseModel):
    skills_used: List[str]
    cognitive_progression: List[str]
    estimated_duration: str  # matches: "15 minutes"
    difficulty_level: str
    scaffolding_summary: Optional[Dict[str, Any]] = None
    time_breakdown: Optional[Dict[str, Any]] = None
    adaptations_made: Optional[List[str]] = None


class LessonResponse(BaseModel):
    topic: str
    grade: str
    subject: str
    curriculum: str
    difficulty: float
    blocks: List[LessonBlock]  #  same as your transform’s output
    metadata: LessonMetadata
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    scaffolds: List[Dict[str, Any]] = []
    scaffold_resources: Optional[List[ScaffoldResource]] = []
