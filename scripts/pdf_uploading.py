import os
import json
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_env_region = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
JSON_FILE = "pdf_descriptions_output.json"
PINECONE_INDEX_NAME = "professional-development-pdfs"
pc = Pinecone(api_key=pinecone_api_key)
client = OpenAI(api_key=OPENAI_API_KEY)
if PINECONE_INDEX_NAME not in [idx["name"] for idx in pc.list_indexes()]:
    pc.create_index(
        name=PINECONE_INDEX_NAME,
        dimension=1536,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region=pinecone_env_region)
    )
    print(f"Created new index: {PINECONE_INDEX_NAME}")
else:
    print(f"ℹ Index '{PINECONE_INDEX_NAME}' already exists.")

with open(JSON_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

index = pc.Index(PINECONE_INDEX_NAME)
for i, item in enumerate(data):
    filename = item.get("filename")
    description = item.get("description")
    if not description or not filename:
        print(f"⚠ Skipping {filename} due to missing data.")
        continue

    try:
        
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[description]
        )
        embedding = response.data[0].embedding

        
        index.upsert([
            {
                "id": f"doc-{i}",
                "values": embedding,
                "metadata": {
                    "filename": filename,
                    "description": description
                }
            }
        ])
        print(f"Embedded & stored: {filename}")

    except Exception as e:
        print(f" Error embedding {filename}: {e}")

print("All descriptions embedded and stored in Pinecone.")
