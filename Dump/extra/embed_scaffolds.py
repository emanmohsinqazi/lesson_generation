"""
Script to process scaffold PDFs, generate embeddings, and upsert them to Pinecone.
"""

import asyncio
import sys
from pathlib import Path
import fitz  # PyMuPDF

sys.path.append(str(Path(__file__).parent.parent))

from pinecone import Pinecone
import openai
from app.config import settings
from app.utils.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)


class ScaffoldEmbeddingGenerator:
    def __init__(self):
        self.client = openai.OpenAI(api_key=settings.openai_api_key)
        self.model = "text-embedding-3-small"
        self.base_dir = Path(__file__).parent.parent / "data"

    async def extract_text_from_pdf(self, pdf_path: str) -> str:
        try:
            doc = fitz.open(pdf_path)
            text = ""
            for page in doc:
                text += page.get_text()
            return text.strip()
        except Exception as e:
            logger.error(f"Failed to extract text from PDF: {pdf_path}", error=str(e))
            return ""

    async def generate_embedding(self, text: str) -> list[float]:
        response = self.client.embeddings.create(
            model=self.model,
            input=text
        )
        return response.data[0].embedding

    async def process_scaffold_pdfs(self) -> list:
        vectors = []
        scaffold_types = ["buildit-data", "sayit-data", "mapit-data"]

        for scaffold_type in scaffold_types:
            normalized_scaffold = scaffold_type.replace("-data", "")
            scaffold_dir = self.base_dir / scaffold_type / "pdf-data"

            if not scaffold_dir.exists():
                logger.warning(f"PDF directory not found: {scaffold_dir}")
                continue

            pdf_files = list(scaffold_dir.glob("**/*.pdf"))
            if not pdf_files:
                logger.warning(f"No PDF files found in {scaffold_dir}")
                continue

            for pdf_path in pdf_files:
                try:
                    file_name = pdf_path.name
                    parent_dir = pdf_path.parent.name
                    skill_name = parent_dir if parent_dir != "pdf-data" else file_name.replace(".pdf", "")

                    text = await self.extract_text_from_pdf(str(pdf_path))
                    if not text:
                        continue

                    vector_id = f"{normalized_scaffold}-{skill_name}-{file_name.replace('.pdf', '').replace(' ', '_')}"
                    embedding = await self.generate_embedding(text)

                    vector = {
                        "id": vector_id,
                        "values": embedding,
                        "metadata": {
                            "scaffold_type": normalized_scaffold.lower(),  
                            "skill_name": skill_name.lower(),    
                            "file_name": file_name,
                            "content_type": "pdf",
                            "file_path": str(pdf_path.relative_to(self.base_dir)),
                            "content": text
                        }
                    }

                    vectors.append(vector)
                    logger.info(f"Processed PDF: {file_name} | {normalized_scaffold} | {skill_name}")

                    await asyncio.sleep(0.5)

                except Exception as e:
                    logger.error(f"Error processing PDF {pdf_path}", error=str(e))

        return vectors


async def upsert_to_pinecone(vectors: list):
    pc = Pinecone(api_key=settings.pinecone_api_key)
    index = pc.Index(settings.pinecone_index_name)

    batch_size = 50
    for i in range(0, len(vectors), batch_size):
        batch = vectors[i:i + batch_size]
        index.upsert(vectors=batch)
        logger.info(f"Upserted batch {i // batch_size + 1} / {(len(vectors) - 1) // batch_size + 1}")
        await asyncio.sleep(1)

    stats = index.describe_index_stats()
    logger.info(f"Total vectors in index: {stats.total_vector_count}")


async def verify_pinecone_index():
    pc = Pinecone(api_key=settings.pinecone_api_key)
    indexes = pc.list_indexes().names()
    if settings.pinecone_index_name not in indexes:
        logger.info(f"Index '{settings.pinecone_index_name}' not found. Creating it...")
        from setup_pinecone import create_pinecone_index
        created = await create_pinecone_index()
        if not created:
            logger.error("Failed to create Pinecone index")
            return False
        await asyncio.sleep(60)
    return True


async def main():
    logger.info("Starting scaffold PDF embedding process")

    openai.OpenAI(api_key=settings.openai_api_key).models.list()
    logger.info("OpenAI API key verified")

    index_ok = await verify_pinecone_index()
    if not index_ok:
        return False

    embedding_generator = ScaffoldEmbeddingGenerator()
    vectors = await embedding_generator.process_scaffold_pdfs()

    if not vectors:
        logger.warning("No vectors to upsert")
        return False

    logger.info(f"Generated {len(vectors)} vectors")

    await upsert_to_pinecone(vectors)
    logger.info("Done!")
    return True


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
