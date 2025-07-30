# get_skill_card_signed_url.py
import boto3
import os
from botocore.exceptions import ClientError
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
BUCKET_NAME = "structured-learning"
FOLDER_PREFIX = "skill-cards"
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

# def get_skill_card_signed_url(color: str, skill_name: str) -> str:
#     """
#     Given color + skill_name → build public S3 URL and verify object exists.
#     """
#     # Normalize inputs
#     color = color.strip().capitalize()
#     skill_name = skill_name.strip().capitalize()

#     # Build object key: skill-cards/{Color}/{Skill}.png
#     key = f"{FOLDER_PREFIX}/{color}/{skill_name}.png"

#     # Check if object exists
#     try:
#         s3.head_object(Bucket=BUCKET_NAME, Key=key)
#     except ClientError as e:
#         if e.response["Error"]["Code"] == "404":
#             raise FileNotFoundError(f"Skill card not found in S3: {key}")
#         else:
#             raise

#     # Return public S3 URL (not signed)
#     return f"https://{BUCKET_NAME}.s3.amazonaws.com/{key}"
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
    """
    # Normalize inputs (capitalize first letter only)
    color = color.strip().capitalize()
    skill_name = skill_name.strip().capitalize()

    # Build S3 key path
    key = f"{FOLDER_PREFIX}/{color}/{skill_name}.png"

    # Check if the file exists in the bucket
    try:
        s3.head_object(Bucket=BUCKET_NAME, Key=key)
    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            raise FileNotFoundError(f"Skill card not found in S3: {key}")
        else:
            raise RuntimeError(f"Error checking object: {e}")

    # Return the public URL
    return f"https://{BUCKET_NAME}.s3.amazonaws.com/{key}"