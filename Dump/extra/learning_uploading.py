import os
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
S3_BUCKET = "structured-learning"

# New prefix for images
LEARNING_OBJECTIVE_PREFIX = "learning-objective-2"

# Local images folder
LOCAL_IMAGE_FOLDER = r"scripts/learningobjectiveimages"

# Initialize boto3 client
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

def upload_images_to_s3(local_folder, bucket, prefix):
    """Uploads all images from a local folder to an S3 bucket with a given prefix."""
    for filename in os.listdir(local_folder):
        if filename.lower().endswith((".png", ".jpg", ".jpeg", ".gif")):
            local_path = os.path.join(local_folder, filename)
            s3_key = f"{prefix}/{filename}"

            try:
                s3.upload_file(local_path, bucket, s3_key)
                print(f"Uploaded: {filename} → s3://{bucket}/{s3_key}")
            except ClientError as e:
                print(f"Failed to upload {filename}: {e}")

if __name__ == "__main__":
    upload_images_to_s3(LOCAL_IMAGE_FOLDER, S3_BUCKET, LEARNING_OBJECTIVE_PREFIX)
