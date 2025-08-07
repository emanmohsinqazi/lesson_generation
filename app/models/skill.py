from pydantic import BaseModel
from typing import Optional

class Skill(BaseModel):
    skill_id: Optional[str]
    lesson_id: str
    step_id: str
    name: str
    color: str
    category:str
    icon_url: Optional[str]
    pd_resources: Optional[str]
