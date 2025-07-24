import requests
from app.config import settings
from jose import jwt, JWTError, ExpiredSignatureError

def validate_supabase_jwt(token: str) -> dict:
    """
    Validate Supabase JWT by decoding it locally with the secret.
    """
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret, 
            algorithms=["HS256"],
            options={"verify_aud": False},  
        )

        
        return {
            "valid": True,
            "user": {
                "id": payload.get("sub"),
                "email": payload.get("email") or payload.get("user_metadata", {}).get("email"),
                "email_verified": payload.get("user_metadata", {}).get("email_verified"),
                "raw_payload": payload
            }
        }

    except ExpiredSignatureError:
        return {
            "valid": False,
            "error": "Token has expired."
        }

    except JWTError as e:
        return {
            "valid": False,
            "error": f"Token is invalid: {str(e)}"
        }