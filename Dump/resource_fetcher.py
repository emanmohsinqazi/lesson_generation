from typing import List, Dict, Any
from app.core.rag.resource_retriever import ScaffoldResourceRetriever

# Initialize the retriever
scaffold_resource_retriever = ScaffoldResourceRetriever()

# This function will be imported and used elsewhere
async def fetch_relevant_resources_for_skills(
    topic: str,
    curriculum: str,
    skill_blocks: List[Dict[str, Any]]
) -> Dict[str, str]:
    steps = []

    for i, block in enumerate(skill_blocks, start=1):
        steps.append({
            "step_number": i,
            "skill": block.get("skill", {}).get("name", ""),
            "block": block.get("type", "")
        })

    result = await scaffold_resource_retriever.retrieve_resources_for_lesson_plan_steps(
        steps=steps,
        subject="",  # currently unused
        top_k=2
    )

    # Flatten result
    flattened = {}
    for step_num, resources in result.items():
        combined_text = "\n\n".join([r.get("content", "") for r in resources])
        flattened[step_num] = combined_text

    return flattened
