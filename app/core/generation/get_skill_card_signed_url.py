# get_skill_card_signed_url.py

import boto3
import os

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
BUCKET_NAME = "structured-learning"

s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

def get_skill_card_signed_url(color: str, skill_name: str, expires_in=3600) -> str:
    """
    Given color + skill_name → fetch icon image from S3 with signed URL.
    """
    s3_key = f"skill-cards/{color.lower()}_{skill_name.lower().replace(' ', '_')}.svg"

    url = s3.generate_presigned_url(
        ClientMethod='get_object',
        Params={'Bucket': BUCKET_NAME, 'Key': s3_key},
        ExpiresIn=expires_in
    )
    return url
