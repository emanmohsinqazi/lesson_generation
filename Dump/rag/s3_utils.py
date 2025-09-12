import boto3
import logging
from app.config import settings  # Ensure your settings are correctly wired from .env

logger = logging.getLogger(__name__)

# Load AWS settings
AWS_ACCESS_KEY_ID = settings.aws_access_key_id
AWS_SECRET_ACCESS_KEY = settings.aws_secret_access_key
AWS_REGION = settings.aws_region
BUCKET_NAME = settings.s3_bucket_name
S3_PREFIX = settings.s3_prefix

# Setup S3 client
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

def get_skill_card_signed_url(color: str, skill_name: str, expiration: int = 3600) -> str:
    """
    Generate a signed S3 URL for the skill icon based on color and skill name.
    Searches within: {S3_PREFIX}/{Color}/ for a file containing the skill_name.
    """
    color_folder = color.capitalize()
    skill_name_lower = skill_name.strip().lower()
    prefix_path = f"{S3_PREFIX}/{color_folder}/"

    try:
        logger.info(f"Searching for skill '{skill_name_lower}' in '{prefix_path}'")
        response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=prefix_path)

        if 'Contents' not in response:
            logger.warning(f"No files found under: {prefix_path}")
            return ""

        for obj in response['Contents']:
            key = obj['Key']
            filename = key.split("/")[-1].strip().lower()
            logger.debug(f"Checking filename '{filename}' against skill '{skill_name_lower}'")

            if skill_name_lower in filename:
                signed_url = s3.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': BUCKET_NAME, 'Key': key},
                    ExpiresIn=expiration
                )
                logger.info(f"Matched skill card: {filename}")
                return signed_url

        logger.warning(f"No match for skill '{skill_name}' in color folder '{color_folder}'")
        return ""

    except Exception as e:
        logger.error(f"Error generating skill card URL: {e}")
        return ""
