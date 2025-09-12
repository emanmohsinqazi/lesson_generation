import os
from pinecone import Pinecone
from dotenv import load_dotenv
load_dotenv() 
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_env_region = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
openai_key = os.getenv("OPENAI_API_KEY")
pc = Pinecone(api_key=pinecone_api_key)
indexes = pc.list_indexes()

print("Pinecone Indexes:")
for idx in indexes:
    print("-", idx)
