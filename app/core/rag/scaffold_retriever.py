from typing import List, Dict, Any, Optional, Tuple
from pinecone import Pinecone
from app.config import settings
from app.core.rag.embedder import text_embedder
from app.utils.logging import get_logger

logger = get_logger(__name__)


class ScaffoldResourceRetriever:
    def __init__(self):
        self._pinecone = Pinecone(api_key=settings.pinecone_api_key)
        self._index = None
        self._initialize_pinecone()

    def _initialize_pinecone(self):
        """Connect to scaffold-resources-final index"""
        try:
            indexes = self._pinecone.list_indexes().names()
            if settings.pinecone_resource_index_name not in indexes:
                logger.warning("Scaffold resource index not found", index_name=settings.pinecone_resource_index_name)
            else:
                self._index = self._pinecone.Index(settings.pinecone_resource_index_name)
                logger.info("Connected to scaffold resource index")
        except Exception as e:
            logger.error("Failed to initialize scaffold resource retriever", error=str(e))

    async def retrieve_resources_for_lesson_plan_steps(
        self,
        steps: List[Dict[str, Any]],
        subject: Optional[str] = None,
        top_k: int = 2
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Given lesson plan steps (each with skill_name and block), fetch top K resources for each.
        Returns a dict: key = "step_{n}", value = list of resources.
        """
        if not self._index:
            logger.warning("Pinecone index not ready")
            return {}

        all_results = {}

        for i, step in enumerate(steps, start=1):
            skill_name = step.get("skill", "").lower()
            block = step.get("block", "").lower()
            if not skill_name or not block:
                continue

            query_text = f"{skill_name} {block} teaching resource"
            if subject:
                query_text += f" {subject}"

            query_embedding = await text_embedder.embed_text(query_text)

            filter_conditions = {
                "skill_name": {"$eq": skill_name},
                "scaffold_type": {"$eq": block}
            }
            if subject:
                filter_conditions["subject"] = {"$eq": subject}

            try:
                search_results = self._index.query(
                    vector=query_embedding,
                    top_k=top_k,
                    include_values=False,
                    include_metadata=True,
                    filter=filter_conditions
                )

                matches = []
                for match in search_results.matches:
                    matches.append({
                        "id": match.id,
                        "score": match.score,
                        "skill_name": match.metadata.get("skill_name", ""),
                        "block_type": match.metadata.get("scaffold_type", ""),
                        "content": match.metadata.get("content", "")[:500],
                        "file_name": match.metadata.get("file_name", ""),
                        "file_path": match.metadata.get("file_path", ""),
                        "content_type": match.metadata.get("content_type", ""),
                    })

                all_results[f"step_{i}"] = matches

            except Exception as e:
                logger.error("Error querying Pinecone for step", step_number=i, error=str(e))
                all_results[f"step_{i}"] = []

        logger.info("Retrieved resources for lesson plan steps", total=len(all_results))
        return all_results


scaffold_resource_retriever = ScaffoldResourceRetriever()
