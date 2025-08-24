from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional
from enum import Enum
from app.models.responses import BlockType 
class StepRequest(BaseModel):
    """
    Request schema for remixing or adding a lesson step.
    """

    difficulty: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional difficulty override (0.0 easy → 1.0 hard). Ignored in automatic mode."
    )

    complexity_mode: Optional[str] = Field(
        default="automatic",
        description="Mode for generating complexity: 'automatic' or 'manual'."
    )

    preferred_blocks: Optional[List[BlockType]] = Field(
        default=None,
        description="Optional preferred block types for the new step (e.g., ['MapIt', 'SayIt'])."
    )
class AddStepRequest(StepRequest):
    position: int = Field(..., description="Position in the lesson where the new step should be inserted")
class BlockType(str, Enum):
    MAP_IT = "MapIt"
    SAY_IT = "SayIt"
    BUILD_IT = "BuildIt"


class LessonRequest(BaseModel):
    organization_id: str = Field(
         description="Optional organization ID if applicable"
    )
    grade: str = Field(..., description="Grade level (e.g., 'Year 4', 'Grade 5')")
    curriculum: str = Field(..., description="Curriculum standard (e.g., 'UK KS2', 'NGSS')")
    program: str = Field(..., description="Program within curriculum (e.g., 'PYP', 'IGCSE')")  
    subject: str = Field(..., description="Subject area (e.g., 'Science', 'Mathematics')")
    topic: str = Field(..., description="Specific topic for the lesson")
    learning_objective: Optional[str] = Field(
        default=None, description="Optional learning objective to align with"
    )  

    difficulty: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Difficulty level from 0.0 (easy) to 1.0 (hard)"
    )

    step_count: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Number of blocks to generate"
    )

    preferred_blocks: Optional[List[BlockType]] = Field(
        default=None,
        description="Optional preference for block types, e.g., ['MapIt', 'SayIt']"
    )

    available_time_minutes: Optional[int] = Field(
        default=45,
        ge=10,
        le=120,
        description="Available lesson time in minutes"
    )

    lesson_generation_count: int = Field(
        default=1,
        ge=1,
        le=5,
        description="How many lessons to generate (max 5)"
    )

    complexity_mode: Optional[str] = "automatic"

    step_difficulties: Optional[List[List[float]]] = None

    @field_validator("topic")
    def topic_not_numeric(cls, v):
        if v.strip().isdigit():
            raise ValueError("Topic must not be a number only.")
        return v

    @field_validator("subject")
    def subject_not_numeric(cls, v):
        if v.strip().isdigit():
            raise ValueError("Subject must not be a number only.")
        return v

    @field_validator("program")
    def program_not_empty(cls, v):
        if not v.strip():
            raise ValueError("Program must not be empty.")
        return v

    @field_validator("available_time_minutes")
    def validate_time_vs_steps(cls, v, info):
        step_count = info.data.get("step_count")
        if v is not None and step_count:
            min_time_needed = step_count * 5
            if v < min_time_needed:
                raise ValueError(
                    f"Available time ({v} min) is too short for {step_count} steps. "
                    f"Minimum needed: {min_time_needed} min."
                )
        return v

    @model_validator(mode="after")
    def validate_manual_mode_step_difficulties(self):
        if self.complexity_mode == "manual":
            if not self.step_difficulties:
                raise ValueError("In 'manual' mode, step_difficulties must be provided.")
            if len(self.step_difficulties) != self.lesson_generation_count:
                raise ValueError(
                    f"step_difficulties must match lesson_generation_count ({self.lesson_generation_count})."
                )
            for idx, sd in enumerate(self.step_difficulties):
                if len(sd) != self.step_count:
                    raise ValueError(
                        f"For lesson {idx+1}, step_difficulties length must equal step_count ({self.step_count})."
                    )
        return self

    @model_validator(mode="after")
    def validate_auto_mode_no_difficulty(self):
        if self.complexity_mode != "manual" and self.difficulty != 0.5:
            raise ValueError(
                "In automatic mode, you should not supply a custom difficulty. It will be generated."
            )
        return self
