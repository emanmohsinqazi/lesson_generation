from pydantic import BaseModel
from typing import Optional, List, Dict

class Skill(BaseModel):
    skill_id: Optional[str]
    lesson_id: str
    step_id: str
    name: str
    color: str
    category: str
    icon_url: Optional[str]
    pd_resources: Optional[List[str]] = []
    pd_resources_pdfs: Optional[List[str]] = []
    pd_resources_with_scores: Optional[List[Dict]] = []
    pd_resources_pdfs_with_scores: Optional[List[Dict]] = []
