import boto3


AWS_ACCESS_KEY_ID = "AKIAQMEY6GZSNYUU7JNP"
AWS_SECRET_ACCESS_KEY = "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"
AWS_REGION = "us-east-1"
BUCKET_NAME = "structured-learning"
S3_PREFIX = "skill-cards"

# === S3 Client ===
s3 = boto3.client(
    's3',
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION
)

# === Function: Search and Return Signed Image URL ===
def get_skill_card_signed_url(color, skill_name, expiration=3600):
    # Normalize input
    color_folder = color.capitalize()
    skill_name_lower = skill_name.lower()
    prefix_path = f"{S3_PREFIX}/{color_folder}/"

    try:
        response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=prefix_path)
        if 'Contents' not in response:
            return f"No files found in {prefix_path}"

        for obj in response['Contents']:
            key = obj['Key']
            filename = key.split("/")[-1]
            if skill_name_lower in filename.lower():
                # Generate presigned URL
                url = s3.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': BUCKET_NAME, 'Key': key},
                    ExpiresIn=expiration  # Time in seconds (default: 1 hour)
                )
                return url

        return f"No matching skill found for '{skill_name}' in '{color}'"
    except Exception as e:
        return f"Error: {str(e)}"

# === Example Usage ===
if __name__ == "_main_":
    print("hello")
    color = "blue"
    skill = "categorise"

    result = get_skill_card_signed_url(color, skill)
    print("Signed URL:", result)