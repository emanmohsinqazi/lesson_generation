from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any


class Skill(BaseModel):
    skill_id: Optional[str]
    lesson_id: str
    step_id: str
    name: str
    color: str
    category: str
    icon_url: Optional[str]


