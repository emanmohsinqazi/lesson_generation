from fastapi import APIRouter, Query
from typing import Optional
from app.core.rag.resource_retriever import ScaffoldResourceRetriever

scaffold_resource_retriever = ScaffoldResourceRetriever()

router = APIRouter(prefix="/resources", tags=["resources"])


@router.get("/by-skill")
async def get_scaffold_resources(
    skill: str = Query(..., description="Skill name to search for"),
    scaffold_type: Optional[str] = Query(None, description="Optional scaffold type"),
    content_type: Optional[str] = Query(None, description="Optional content type"),
    top_k: int = Query(5, description="Number of results to retrieve")
):
    results = await scaffold_resource_retriever.retrieve_resources(
        skill_name=skill,
        scaffold_type=scaffold_type,
        content_type=content_type,
        top_k=top_k
    )
    return {"results": results}
