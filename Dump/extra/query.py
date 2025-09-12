import os
from dotenv import load_dotenv
import openai
from pinecone import Pinecone
import boto3
load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")
pinecone_api_key = os.getenv("PINECONE_API_KEY")
pinecone_index_name = os.getenv("PINECONE_INDEX_NAME", "image-descriptions-index")
aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
aws_region = os.getenv("AWS_REGION", "us-east-1")
bucket_name = os.getenv("BUCKET_NAME", "structured-learning")
s3_prefix = os.getenv("S3_PREFIX", "pd_resources")
openai.api_key = openai_api_key
EMBEDDING_MODEL = "text-embedding-3-small"  
pc = Pinecone(api_key=pinecone_api_key)
index = pc.Index(pinecone_index_name)
s3 = boto3.client(
    "s3",
    aws_access_key_id=aws_access_key_id,
    aws_secret_access_key=aws_secret_access_key,
    region_name=aws_region
)
def get_image_url(filename: str, expires_in=3600) -> str:
    key = f"{s3_prefix}/{filename}"
    try:
        url = s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': bucket_name, 'Key': key},
            ExpiresIn=expires_in
        )
        return url
    except Exception as e:
        print(f"Failed to generate URL for {filename}: {e}")
        return f"https://{bucket_name}.s3.{aws_region}.amazonaws.com/{key}"

def query_images(user_query: str, top_k=3):
    try:
        print("[INFO] Getting OpenAI embedding for query...")
        response = openai.embeddings.create(
            input=user_query,
            model=EMBEDDING_MODEL
        )
        query_embedding = response.data[0].embedding

        result = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        )

        matches = result.get("matches", [])

        if matches:
            print("\nTop Matches:")
            for match in matches:
                metadata = match['metadata']
                filename = metadata.get('filename')
                description = metadata.get('description')
                score = match['score']
                url = get_image_url(filename)

                print(f"\nFile: {filename}")
                print(f"Description: {description}")
                print(f"Score: {score:.3f}")
                print(f"Image URL: {url}")
        else:
            print("No matches found.")

    except Exception as e:
        print(f"[ERROR] Error during query: {e}")

if __name__ == "__main__":
    user_input = input("Enter your query: ").strip()
    if user_input:
        query_images(user_input)
    else:
        print("Empty input. Please enter a valid search query.")
