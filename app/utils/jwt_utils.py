import jwt
from datetime import datetime, timedelta
from app.config import settings


def create_jwt_token(user_id: str) -> str:
    expiry = datetime.utcnow() + timedelta(minutes=int(settings.jwt_expiry_minutes))
    payload = {
        "sub": user_id,
        "exp": expiry,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token
