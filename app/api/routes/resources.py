from fastapi import APIRouter, Query
from typing import Optional
from app.core.rag.resource_retriever import ScaffoldResourceRetriever
from fastapi import APIRouter, Depends, HTTPException
from app.dependencies import get_current_user
scaffold_resource_retriever = ScaffoldResourceRetriever()

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("/by-skill")
async def get_scaffold_resources(
    skill: str = Query(..., description="Skill name to search for"),
    scaffold_type: Optional[str] = Query(None, description="Optional scaffold type"),
    content_type: Optional[str] = Query(None, description="Optional content type"),
    top_k: int = Query(5, description="Number of results to retrieve"),
    current_user: Optional[str] = Depends(get_current_user)
):
    results = await scaffold_resource_retriever.retrieve_resources(
        skill_name=skill,
        scaffold_type=scaffold_type,
        content_type=content_type,
        top_k=top_k
    )
    return {
        "user_id": current_user,  # optional: return or log it
        "results": results
    }