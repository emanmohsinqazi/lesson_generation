import os
import json
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from supabase import create_client, Client
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Pinecone + OpenAI
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_env_region = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
PINECONE_INDEX_NAME = "video-captions-index"

pc = Pinecone(api_key=pinecone_api_key)
client = OpenAI(api_key=OPENAI_API_KEY)

# Create index if not exists
if PINECONE_INDEX_NAME not in [idx["name"] for idx in pc.list_indexes()]:
    pc.create_index(
        name=PINECONE_INDEX_NAME,
        dimension=1536,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region=pinecone_env_region)
    )
    print(f"✅ Created new index: {PINECONE_INDEX_NAME}")
else:
    print(f"ℹ Index '{PINECONE_INDEX_NAME}' already exists.")

# Fetch data from Supabase
response = supabase.table("videos").select("*").execute()
videos = response.data

if not videos:
    print("⚠ No videos found in Supabase.")
    exit()

index = pc.Index(PINECONE_INDEX_NAME)

# Loop through each video
for video in videos:
    video_id = video["id"]  # UUID
    title = video["title"]
    captions = video["captions"]
    url = video["url"]

    if not title or not captions:
        print(f"⚠ Skipping {video_id} due to missing data.")
        continue

    # Combine title + captions for embedding
    text_input = f"Title: {title}\nCaptions: {captions}"

    try:
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[text_input]
        )
        embedding = response.data[0].embedding

        index.upsert([
            {
                "id": str(video_id),  # use UUID as vector ID
                "values": embedding,
                "metadata": {
                    "title": title,
                    "url": url,
                    "captions": captions
                }
            }
        ])
        print(f" Embedded & stored: {title}")

    except Exception as e:
        print(f" Error embedding {title}: {e}")

print(" All videos embedded and stored in Pinecone.")

