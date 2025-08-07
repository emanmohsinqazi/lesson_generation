import logging
from typing import List, Dict, Any
from app.core.vector_search import search_similar_scaffolds

logger = logging.getLogger(__name__)

class ScaffoldResourceRetriever:
    def __init__(self):
        logger.info("ScaffoldResourceRetriever initialized.")

    async def retrieve_resources_for_lesson_plan_steps(
        self,
        blocks: List[Dict[str, Any]],
        top_k: int = 2
    ) -> Dict[str, List[Dict[str, Any]]]:
        logger.info(f"Starting scaffold retrieval for {len(blocks)} steps (top_k={top_k})")
        step_to_matches = {}

        for idx, step in enumerate(blocks, start=1):
            step_key = str(idx)

            scaffold_type = (step.get("block") or "").lower()
            skill_name = (step.get("skill") or "").lower()

            if not scaffold_type or not skill_name:
                logger.warning(f"[Step {step_key}] Missing scaffold_type or skill_name, skipping...")
                step_to_matches[step_key] = []
                continue

            query = f"{scaffold_type} {skill_name}"
            logger.info(f"[Step {step_key}] Querying for: '{query}'")

            matches = await search_similar_scaffolds(
                query=query,
                scaffold_type=scaffold_type,
                skill_name=skill_name,
                top_k=top_k
            )

            if matches:
                logger.info(f"[Step {step_key}] Found {len(matches)} matches")
                step_to_matches[step_key] = matches
            else:
                logger.warning(f"[Step {step_key}] No matches found. Fallback with skill only...")

                fallback_matches = await search_similar_scaffolds(
                    query=skill_name,
                    scaffold_type=scaffold_type,
                    top_k=1
                )

                if fallback_matches:
                    logger.info(f"[Step {step_key}] Fallback returned {len(fallback_matches)} match(es)")
                    step_to_matches[step_key] = fallback_matches
                else:
                    logger.warning(f"[Step {step_key}] No fallback matches found.")
                    step_to_matches[step_key] = []

        logger.info("Completed scaffold retrieval.")
        return step_to_matches


scaffold_resource_retriever = ScaffoldResourceRetriever()
