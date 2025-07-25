from supabase import create_client, Client
from app.config import settings
from typing import Dict, Any

def create_supabase_client() -> Client:
    if not settings.supabase_url or not settings.supabase_key:
        raise ValueError("Supabase URL and Key are required in environment variables.")

    return create_client(settings.supabase_url, settings.supabase_key)

async def sign_in_with_password(email: str, password: str) -> Dict[str, Any]:
    supabase = create_supabase_client()
    try:
        response = supabase.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        return {
            "success": True,
            "user": response.user,
            "session": response.session,
            "access_token": response.session.access_token if response.session else None
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "access_token": None
        }
