import asyncio
import jwt
from app.config import settings
from app.database.supabase_client import supabase_client
from app.utils.logging import get_logger

logger = get_logger(__name__)

# --- JWT decoding ---
def decode_jwt_token(token: str) -> str:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )
        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("No 'sub' field found in token.")
        logger.info(f"Decoded user_id from token: {user_id}")
        return user_id
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token")


#supbase--check
async def check_user_exists(user_id: str):
    logger.info(f"Checking if user_id '{user_id}' exists in Supabase...")
    result = supabase_client.service_client.from_("user_profile").select("id").eq("id", user_id).execute()

    if result.data and len(result.data) > 0:
        logger.info(f" User ID '{user_id}' exists in database.")
    else:
        logger.warning(f" User ID '{user_id}' not found in database.")



if __name__ == "__main__":
    token = input("Paste your JWT token: ").strip()
    try:
        user_id = decode_jwt_token(token)
        asyncio.run(check_user_exists(user_id))
    except Exception as e:
        logger.error(f" Error: {str(e)}")
