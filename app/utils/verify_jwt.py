from jose import jwt, JWTError, ExpiredSignatureError
from app.config import settings

def verify_supabase_jwt(token: str):
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            options={"verify_aud": False}
        )
        return payload["user_metadata"]["email_verified"]
    except ExpiredSignatureError:
        raise Exception("Token has expired.")
    except JWTError as e:
        raise Exception(f"Token is invalid: {e}")
