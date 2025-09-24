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
from openai import OpenAI
from botocore.exceptions import ClientError
from supabase import create_client, Client
client = OpenAI()
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
S3_BUCKET = "structured-learning"

SKILL_CARDS_FOLDER = "skill-cards"
PD_RESOURCE_PREFIX = "pd_resources"
PD_PDFS_PREFIX = "pd_pdfs"
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Pinecone + OpenAI
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_env_region = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

pc = Pinecone(api_key=pinecone_api_key)
client = OpenAI(api_key=OPENAI_API_KEY)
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


def get_skill_card_url(skill_color, skill_name):
    # Normalize inputs
    skill_color = skill_color.strip().capitalize()
    skill_name = " ".join(word.capitalize() for word in skill_name.strip().split())

    # Construct the object key
    key = f"{SKILL_CARDS_FOLDER}/{skill_color}/{skill_name}.png"

    # Initialize boto3 S3 client
    s3 = boto3.client(
        "s3",
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )

    # Check if object exists
    try:
        s3.head_object(Bucket=S3_BUCKET, Key=key)
    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            raise FileNotFoundError(f"Skill card not found in S3: {key}")
        else:
            raise

    # Return public S3 URL
    return f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"
def get_pd_resource_url(topic: str, subject: str) -> dict:
    """
    Fetch the most relevant image (JPG/PNG) and PDF from separate Pinecone indexes
    based on the description in metadata.
    Images go to 'pd_resources', PDFs go to 'pd_resources_pdfs'.
    Each also has a corresponding _with_scores list containing dicts with url & score.
    """
    query = f"{topic.strip()} {subject.strip()}"

    pd_resources = []           # URLs only (for Lesson model)
    pd_resources_pdfs = []      # URLs only (for Lesson model)
    pd_resources_with_scores = []      # URL + score
    pd_resources_pdfs_with_scores = [] # URL + score

    try:
        print("[INFO] Getting OpenAI embedding for query...")
        embedding_response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[query]
        )
        query_embedding = embedding_response.data[0].embedding

        # Pinecone indexes
        image_index = pc.Index("image-descriptions-index")
        pdf_index = pc.Index("professional-development-pdfs")

        # --- Query Images Index ---
        image_matches = image_index.query(
            vector=query_embedding,
            top_k=1,  # most relevant only
            include_metadata=True
        ).get("matches", [])

        # --- Query PDFs Index ---
        pdf_matches = pdf_index.query(
            vector=query_embedding,
            top_k=1,  # most relevant only
            include_metadata=True
        ).get("matches", [])

        s3 = boto3.client(
            "s3",
            region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY
        )

        # --- Handle Most Relevant Image ---
        if image_matches:
            best_image = image_matches[0]
            filename = (best_image.metadata.get("filename") or "").strip()
            description = best_image.metadata.get("description", "")
            score = best_image.get("score", None)
            print(f"[INFO] Best Image Match: {filename} (score={score}) — {description}")

            if filename.lower().endswith((".jpg", ".jpeg", ".png")):
                key = f"pd_resources/{filename}"
                try:
                    s3.head_object(Bucket=S3_BUCKET, Key=key)
                    url = f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"
                    pd_resources.append(url)
                    pd_resources_with_scores.append({"url": url, "score": score})
                except ClientError as e:
                    if e.response["Error"]["Code"] == "404":
                        print(f"[WARN] Image not found in S3: {key}")
                    else:
                        raise

        # --- Handle Most Relevant PDF ---
        if pdf_matches:
            best_pdf = pdf_matches[0]
            filename = (best_pdf.metadata.get("filename") or "").strip()
            description = best_pdf.metadata.get("description", "")
            score = best_pdf.get("score", None)
            print(f"[INFO] Best PDF Match: {filename} (score={score}) — {description}")

            if filename.lower().endswith(".pdf"):
                key = f"pd_pdfs/{filename}"
                try:
                    s3.head_object(Bucket=S3_BUCKET, Key=key)
                    url = f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"
                    pd_resources_pdfs.append(url)
                    pd_resources_pdfs_with_scores.append({"url": url, "score": score})
                except ClientError as e:
                    if e.response["Error"]["Code"] == "404":
                        print(f"[WARN] PDF not found in S3: {key}")
                    else:
                        raise

        return {
            # URLs only — safe for Lesson model
            "pd_resources": pd_resources,
            "pd_resources_pdfs": pd_resources_pdfs,

            # Detailed versions — include score for API usage
            "pd_resources_with_scores": pd_resources_with_scores,
            "pd_resources_pdfs_with_scores": pd_resources_pdfs_with_scores
        }

    except Exception as e:
        print(f"[ERROR] Error retrieving PD resources: {e}")
        return {
            "pd_resources": [],
            "pd_resources_pdfs": [],
            "pd_resources_with_scores": [],
            "pd_resources_pdfs_with_scores": []
        }



def get_pd_resource_url_with_learning_objective(learning_objective: str) -> dict:
    """
    Fetch the most relevant image (JPG/PNG) and PDF from separate Pinecone indexes
    based on the learning objective instead of topic and subject.
    """
    query = learning_objective.strip()

    pd_resources = []           # URLs only (for Lesson model)
    pd_resources_pdfs = []      # URLs only (for Lesson model)
    pd_resources_with_scores = []      # URL + score
    pd_resources_pdfs_with_scores = [] # URL + score

    try:
        print(f"[INFO] Getting OpenAI embedding for learning objective: {learning_objective}")
        embedding_response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[query]
        )
        query_embedding = embedding_response.data[0].embedding

        # Pinecone indexes
        image_index = pc.Index("image-descriptions-index")
        pdf_index = pc.Index("professional-development-pdfs")

        # --- Query Images Index ---
        image_matches = image_index.query(
            vector=query_embedding,
            top_k=1,  # most relevant only
            include_metadata=True
        ).get("matches", [])

        # --- Query PDFs Index ---
        pdf_matches = pdf_index.query(
            vector=query_embedding,
            top_k=1,  # most relevant only
            include_metadata=True
        ).get("matches", [])

        s3 = boto3.client(
            "s3",
            region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY
        )

        # --- Handle Most Relevant Image ---
        if image_matches:
            best_image = image_matches[0]
            filename = (best_image.metadata.get("filename") or "").strip()
            description = best_image.metadata.get("description", "")
            score = best_image.get("score", None)
            print(f"[INFO] Best Image Match for learning objective: {filename} (score={score}) — {description}")

            if filename.lower().endswith((".jpg", ".jpeg", ".png")):
                key = f"pd_resources/{filename}"
                try:
                    s3.head_object(Bucket=S3_BUCKET, Key=key)
                    url = f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"
                    pd_resources.append(url)
                    pd_resources_with_scores.append({"url": url, "score": score})
                except ClientError as e:
                    if e.response["Error"]["Code"] == "404":
                        print(f"[WARN] Image not found in S3: {key}")
                    else:
                        raise

        # --- Handle Most Relevant PDF ---
        if pdf_matches:
            best_pdf = pdf_matches[0]
            filename = (best_pdf.metadata.get("filename") or "").strip()
            description = best_pdf.metadata.get("description", "")
            score = best_pdf.get("score", None)
            print(f"[INFO] Best PDF Match for learning objective: {filename} (score={score}) — {description}")

            if filename.lower().endswith(".pdf"):
                key = f"pd_pdfs/{filename}"
                try:
                    s3.head_object(Bucket=S3_BUCKET, Key=key)
                    url = f"https://{S3_BUCKET}.s3.amazonaws.com/{key}"
                    pd_resources_pdfs.append(url)
                    pd_resources_pdfs_with_scores.append({"url": url, "score": score})
                except ClientError as e:
                    if e.response["Error"]["Code"] == "404":
                        print(f"[WARN] PDF not found in S3: {key}")
                    else:
                        raise

        return {
            # URLs only — safe for Lesson model
            "pd_resources": pd_resources,
            "pd_resources_pdfs": pd_resources_pdfs,

            # Detailed versions — include score for API usage
            "pd_resources_with_scores": pd_resources_with_scores,
            "pd_resources_pdfs_with_scores": pd_resources_pdfs_with_scores
        }

    except Exception as e:
        print(f"[ERROR] Error retrieving PD resources with learning objective: {e}")
        return {
            "pd_resources": [],
            "pd_resources_pdfs": [],
            "pd_resources_with_scores": [],
            "pd_resources_pdfs_with_scores": []
        }


def get_pd_resource_url_unified(topic: str = None, subject: str = None, learning_objective: str = None) -> dict:
    """
    Unified function that can work with either topic+subject or learning_objective.
    Prioritizes learning_objective if provided.
    """
    if learning_objective:
        return get_pd_resource_url_with_learning_objective(learning_objective)
    elif topic and subject:
        return get_pd_resource_url(topic, subject)  
    else:
        raise ValueError("Either learning_objective or both topic and subject must be provided")
def get_relevant_videos(topic: str, skill: str, step_title: str, step_description: str, top_k: int = 1):
    """
    Find the top_k most relevant video captions and titles from Pinecone,
    guaranteeing a URL (Supabase first, then Pinecone metadata).
    """
    PINECONE_INDEX_NAME = "video-captions-index"
    query = f"Topic: {topic.strip()} | Skill: {skill.strip()} | Step: {step_title.strip()} | Description: {step_description.strip()}"

    try:
        embedding_response = client.embeddings.create(
            model="text-embedding-3-small",
            input=[query]
        )
        query_embedding = embedding_response.data[0].embedding
        index = pc.Index(PINECONE_INDEX_NAME)
        matches = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        ).get("matches", [])

        results = []
        for match in matches:
            video_id = match.get("id")
            score = match.get("score", 0.0)

            if not video_id:
                continue

        
            try:
                db_resp = supabase.table("videos").select("id,title,url").eq("id", video_id).execute()
                if db_resp.data:
                    row = db_resp.data[0]
                    results.append({
                        "id": row["id"],
                        "title": row.get("title", "Unknown"),
                        "url": row.get("url", ""),
                        "score": score
                    })
                    continue
            except Exception as db_err:
                print(f"[WARN] Supabase lookup failed for {video_id}: {db_err}")
            meta = match.get("metadata", {}) or {}
            results.append({
                "id": video_id,
                "title": meta.get("title", "Unknown"),
                "url": meta.get("url", ""), 
                "score": score
            })

        print(f"[INFO] Found {len(results)} relevant videos for: {query}")
        return results

    except Exception as e:
        print(f"[ERROR] Failed to retrieve relevant videos: {e}")
        return []
