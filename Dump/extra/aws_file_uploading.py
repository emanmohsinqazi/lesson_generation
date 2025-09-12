import os
import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = "us-east-1"
S3_BUCKET = "structured-learning"
PD_PDFS_PREFIX = "pd_pdfs"
LOCAL_PDF_FOLDER = r"G:\fyp relevant\work\New folder\ai-lesson-generation\data\Professional Dev Resources PDFs"
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

def upload_pdfs_to_s3(local_folder, bucket, prefix):
    """Uploads all PDFs from a local folder to an S3 bucket with a given prefix."""
    for filename in os.listdir(local_folder):
        if filename.lower().endswith(".pdf"):
            local_path = os.path.join(local_folder, filename)
            s3_key = f"{prefix}/{filename}"

            try:
                s3.upload_file(local_path, bucket, s3_key)
                print(f"Uploaded: {filename} → s3://{bucket}/{s3_key}")
            except ClientError as e:
                print(f"Failed to upload {filename}: {e}")

if __name__ == "__main__":
    upload_pdfs_to_s3(LOCAL_PDF_FOLDER, S3_BUCKET, PD_PDFS_PREFIX)
