import os
import logging
from typing import List, Dict, Any
from dotenv import load_dotenv

from openai import OpenAI
from pinecone import Pinecone

from app.config import settings

# Load .env for local dev (if needed)
load_dotenv()

# Setup logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Initialize Pinecone
pc = Pinecone(api_key=settings.pinecone_api_key)
index = pc.Index(settings.pinecone_index_name)

# Initialize OpenAI client
#client = OpenAI(api_key=settings.openai_api_key)
import openai
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key)

def get_embedding(text: str, model: str = "text-embedding-3-small") -> List[float]:
    try:
        response = client.embeddings.create(
            input=[text],
            model=model
        )
        return response.data[0].embedding
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        return []


def query_vector_index(
    query_text: str,
    scaffold_type: str,
    skill_name: str,
    top_k: int = 3
) -> List[Dict[str, Any]]:
    logger.info(f"Querying Pinecone for: '{query_text}' with scaffold_type={scaffold_type}, skill_name={skill_name}")
    
    embedding = get_embedding(query_text)
    if not embedding:
        logger.warning("No embedding generated; skipping query.")
        return []

    try:
        results = index.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter={
                "scaffold_type": scaffold_type.lower(),
                **({"skill_name": skill_name.lower()} if skill_name else {})
            }
        )
        matches = results.get("matches", [])
        logger.info(f"Found {len(matches)} matches.")
        return [match.get("metadata", {}) for match in matches]

    except Exception as e:
        logger.error(f"Pinecone query failed: {e}")
        return []


async def search_similar_scaffolds(
    query: str,
    scaffold_type: str,
    skill_name: str = "",
    top_k: int = 3
) -> List[Dict[str, Any]]:
    return query_vector_index(
        query_text=query,
        scaffold_type=scaffold_type,
        skill_name=skill_name,
        top_k=top_k
    )
