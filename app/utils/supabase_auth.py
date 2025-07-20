import requests
from app.config import settings

def validate_supabase_jwt(token: str) -> dict:
    """
    Validate a Supabase JWT by calling Supabase's /auth/v1/user endpoint.
    """
    try:
        response = requests.get(
            f"{settings.supabase_url}/auth/v1/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": settings.supabase_key,
            }
        )

        if response.status_code == 200:
            user = response.json()
            return {
                "valid": True,
                "user": {
                    "id": user["id"],
                    "email": user["email"],
                    "created_at": user["created_at"]
                }
            }

        elif response.status_code == 401:
            return {
                "valid": False,
                "error": "Unauthorized: Invalid or expired token"
            }

        else:
            return {
                "valid": False,
                "error": f"Unexpected response: {response.status_code}: {response.text}"
            }

    except Exception as e:
        return {
            "valid": False,
            "error": f"Token validation error: {str(e)}"
        }
