import os
import json
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
load_dotenv()
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_env_region = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
pinecone_index_name = os.getenv("PINECONE_INDEX_NAME", "image-descriptions-index")
openai_key = os.getenv("OPENAI_API_KEY")
pc = Pinecone(api_key=pinecone_api_key)
client = OpenAI(api_key=openai_key)
if pinecone_index_name in pc.list_indexes().names():
    pc.delete_index(pinecone_index_name)
    print(f"Deleted old index: {pinecone_index_name}")
pc.create_index(
    name=pinecone_index_name,
    dimension=1536,  
    metric='cosine',
    spec=ServerlessSpec(cloud='aws', region=pinecone_env_region)
)
print(f"Created new index: {pinecone_index_name}")
with open("image_descriptions.json", "r", encoding="utf-8") as f:
    image_data = json.load(f)

index = pc.Index(pinecone_index_name)
for i, item in enumerate(image_data):
    description = item["Description"]
    filename = item["File_name"]

    try:
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[description] 
        )
        embedding = response.data[0].embedding

        index.upsert([
            {
                "id": f"img-{i}",
                "values": embedding,
                "metadata": {
                    "filename": filename,
                    "description": description
                }
            }
        ])
    except Exception as e:
        print(f"Error embedding {filename}: {e}")

print(" All descriptions embedded and stored in Pinecone.")
