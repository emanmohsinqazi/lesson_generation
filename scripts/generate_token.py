# import asyncio
# from app.utils.jwt_utils import create_jwt_token
# from app.utils.logging import get_logger

# logger = get_logger(__name__)

# user_id = "0769ff86-cf70-4461-8084-d8884404084"


# async def generate_token_for_user(user_id: str):
#     logger.info(f" Generating token for user_id: {user_id}")
#     token = create_jwt_token(user_id)
#     logger.info(f" JWT Token for user_id {user_id}:\n\n{token}\n")


# if __name__ == "__main__":
#     asyncio.run(generate_token_for_user(user_id))
import asyncio
from supabase import create_client, Client
from app.utils.logging import get_logger

logger = get_logger(__name__)

SUPABASE_URL = "https://qyebolohwjvtngkwgsay.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InF5ZWJvbG9od2p2dG5na3dnc2F5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDcxMzU4NzgsImV4cCI6MjA2MjcxMTg3OH0.h2wuh5S6DwJBWaBHrceelFHqvO1btBjzFV6i0awURsk"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

EMAIL = "omarashrafml001@gmail.com"
PASSWORD = "password123"  
async def register_user(email: str, password: str):
    logger.info(f" Registering user: {email}")
    try:
        response = supabase.auth.sign_up({
            "email": email,
            "password": password
        })

        if response.session and response.session.access_token:
            logger.info(f"User registered successfully. Access token:\n\n{response.session.access_token}\n")
        elif response.user:
            logger.info("User registered but email confirmation may be required.")
        else:
            logger.error(" Registration failed with no session or user returned.")
    except Exception as e:
        logger.exception(" Exception during registration (might already be registered)")

async def generate_token_for_user(email: str, password: str):
    logger.info(f" Signing in user: {email}")
    try:
        response = supabase.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        if response.session and response.session.access_token:
            token = response.session.access_token
            logger.info(f"Access token for {email}:\n\n{token}\n")
        else:
            logger.error(" Login failed: No session returned")
    except Exception as e:
        logger.exception(" Exception during sign-in")
        raise e

async def main():
    await register_user(EMAIL, PASSWORD)
    await generate_token_for_user(EMAIL, PASSWORD)

if __name__ == "__main__":
    asyncio.run(main())