from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List

class Settings(BaseSettings):
    # === API Configuration ===
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=True, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # === OpenAI ===
    openai_api_key: str = Field(alias="OPENAI_API_KEY")
    gemini_api_key: str = Field(alias="GEMINI_API_KEY")
    # === Pinecone ===
    pinecone_api_key: str = Field(alias="PINECONE_API_KEY")
    pinecone_environment: str = Field(alias="PINECONE_ENVIRONMENT")
    pinecone_index_name: str = Field(default="image-descriptions-index", alias="PINECONE_INDEX_NAME")
    pinecone_resource_index_name: str = "image-descriptions-index"

    # === AWS / S3 ===
    aws_access_key_id: str = Field(alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str = Field(alias="AWS_SECRET_ACCESS_KEY")
    aws_region: str = Field(default="us-east-1", alias="AWS_REGION")
    s3_bucket_name: str = Field(default="structured-learning", alias="BUCKET_NAME")
    s3_prefix: str = Field(default="skill-cards", alias="S3_PREFIX")

    # === Supabase ===
    supabase_url: str = Field(alias="SUPABASE_URL")
    supabase_key: str = Field(alias="SUPABASE_KEY")
    supabase_service_role_key: str = Field(alias="SUPABASE_SERVICE_ROLE_KEY")
    supabase_jwt_secret: str = Field(alias="SUPABASE_JWT_SECRET")  

    # === App ===
    secret_key: str = Field(alias="SECRET_KEY")
    cors_origins: List[str] = Field(default=["http://localhost:3000"], alias="CORS_ORIGINS")

    # === JWT ===
    jwt_secret_key: str = Field(alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expiry_minutes: int = Field(default=120, alias="JWT_EXPIRY_MINUTES")

    # === Optional ===
    enable_feedback_collection: bool = False
    enable_block_regeneration: bool = False
    prompt_version: str = "v1"

    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
        "populate_by_name": True
    }

#  Global settings instance
settings = Settings()
