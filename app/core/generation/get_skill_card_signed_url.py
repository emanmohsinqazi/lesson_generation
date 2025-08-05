# get_s3_resource_urls.py

import boto3
import os
from botocore.exceptions import ClientError
import openai
from pinecone import Pinecone
from app.config import settings
import openai 
from openai import OpenAI
import os
import google.generativeai as genai
genai.configure(api_key=settings.gemini_api_key)
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
S3_BUCKET = "structured-learning"

SKILL_CARDS_FOLDER = "skill-cards"
PD_RESOURCE_PREFIX = "pd_resources"
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)
openai.api_key = os.getenv("OPENAI_API_KEY")
pc = Pinecone(api_key=settings.pinecone_api_key)
pinecone_index_name = os.getenv("PINECONE_INDEX_NAME")
index = pc.Index(pinecone_index_name) 


def get_skill_card_signed_url(color: str, skill_name: str) -> str:
    """
    Given color and skill_name, build the public S3 URL and verify the object exists.

    Args:
        color (str): Color category (e.g., "Green")
        skill_name (str): Name of the skill (e.g., "Identify")

    Returns:
        str: Public S3 URL of the image if found

    Raises:
        FileNotFoundError: If the file doesn't exist in the S3 bucket
        RuntimeError: For other S3 access errors
    """
    color = color.strip().capitalize()
    skill_name = skill_name.strip().capitalize()
    key = f"{SKILL_CARDS_FOLDER}/{color}/{skill_name}.png"
    try:
        s3.head_object(Bucket=S3_BUCKET, Key=key)
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "404":
            raise FileNotFoundError(f"Skill card not found: {key}")
        else:
            raise RuntimeError(f"Error checking skill card object: {e}")

    return f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"

def get_pd_resource_url(topic: str, subject: str, expires_in: int = 3600) -> str:
    """
    Get a PD resource URL (preferably signed, fallback to public) based on topic + subject using Gemini and Pinecone.
    """
    query = f"{topic.strip()} {subject.strip()}"

    try:
        print("[INFO] Getting Gemini embedding for query...")
        response = genai.embed_content(
            model="models/embedding-001",
            content=query,
            task_type="retrieval_query"
        )
        query_embedding = response["embedding"]
        print(f"[DEBUG] Embedding length: {len(query_embedding)}")
        pinecone_response = index.query(
            vector=query_embedding,
            top_k=1,
            include_metadata=True
        )
        matches = pinecone_response.get("matches", [])
        if not matches:
            print("[INFO] No matches found in Pinecone.")
            return ""

        filename = matches[0]["metadata"].get("filename")
        if not filename:
            print("[WARN] Match found but no filename in metadata.")
            return ""
        key = f"{PD_RESOURCE_PREFIX}/{filename}"
        try:
            s3.head_object(Bucket=S3_BUCKET, Key=key)
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                print(f"[ERROR] File not found in S3: {key}")
                return ""
            else:
                raise RuntimeError(f"S3 head_object error: {e}")

        
        try:
            signed_url = s3.generate_presigned_url(
                'get_object',
                Params={'Bucket': S3_BUCKET, 'Key': key},
                ExpiresIn=expires_in
            )
            print(f"[INFO] Retrieved signed URL: {signed_url}")
            return signed_url
        except Exception as e:
            print(f"[WARN] Failed to generate signed URL for {filename}: {e}")
            fallback_url = f"https://{S3_BUCKET}.s3.{settings.aws_region}.amazonaws.com/{key}"
            print(f"[INFO] Fallback to public URL: {fallback_url}")
            return fallback_url

    except Exception as e:
        print(f"[ERROR] Error retrieving PD resource: {e}")
        return ""
