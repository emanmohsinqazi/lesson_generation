# from typing import Optional
# from fastapi import Depends, HTTPException, status
# from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
# from app.utils.logging import get_logger

# logger = get_logger(__name__)

# # Security scheme for future JWT implementation
# security = HTTPBearer(auto_error=False)


# async def get_current_user(
#     credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
# ) -> Optional[str]:
#     """
#     Get the current authenticated user
    
#     For MVP: Returns a default user ID
#     For Production: Would validate JWT token and return user ID
    
#     Args:
#         credentials: HTTP Authorization credentials (Bearer token)
        
#     Returns:
#         User ID string or None if not authenticated
#     """
#     # MVP Implementation - return default user
#     # In production, this would:
#     # 1. Validate the JWT token from credentials.credentials
#     # 2. Extract user ID from the token
#     # 3. Return user ID or raise HTTPException for invalid tokens
    
#     if not credentials:
#         # For MVP, allow unauthenticated access with default user
#         logger.debug("No credentials provided, using default MVP user")
#         return "mvp-user-123"
    
#     # Future JWT validation would go here
#     # For now, just log the token presence
#     logger.debug("Credentials present but JWT validation not implemented")
#     return "mvp-user-123"


# async def get_authenticated_user(
#     current_user: Optional[str] = Depends(get_current_user)
# ) -> str:
#     """
#     Require authentication - raises exception if user not authenticated
    
#     Args:
#         current_user: Current user from get_current_user dependency
        
#     Returns:
#         User ID string
        
#     Raises:
#         HTTPException: If user is not authenticated
#     """
#     if not current_user:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Authentication required",
#             headers={"WWW-Authenticate": "Bearer"}
#         )
    
#     return current_user


# # Future extension points for different permission levels
# class PermissionChecker:
#     """Future class for handling different permission levels"""
    
#     def __init__(self, required_permissions: list = None):
#         self.required_permissions = required_permissions or []
    
#     async def __call__(self, current_user: str = Depends(get_authenticated_user)) -> str:
#         """Check if user has required permissions"""
#         # For MVP, all authenticated users have all permissions
#         # In production, this would check user roles/permissions
#         return current_user


# # Pre-configured permission checkers for common use cases
# require_teacher_permissions = PermissionChecker(["create_lessons", "view_lessons"])
# require_admin_permissions = PermissionChecker(["admin_access"])


# # Database dependency helpers
# async def get_lesson_service():
#     """Get lesson service instance"""
#     from app.services.lesson_service import lesson_service
#     return lesson_service


# async def get_storage_service():
#     """Get storage service instance"""
#     from app.services.storage_service import storage_service
#     return storage_service
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.utils.logging import get_logger
from app.config import settings
from app.database.supabase_client import supabase_client
import jwt
from app.database.supabase_client import supabase_client
logger = get_logger(__name__)
security = HTTPBearer(auto_error=False)


def decode_jwt_token(token: str) -> str:
    """
    Decodes JWT and extracts the user_id from 'sub' field.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )
        user_id = payload.get("sub")
        if not user_id:
            logger.error("JWT missing 'sub' field")
            raise ValueError("Missing 'sub' in token")
        return user_id
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token expired")
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        logger.warning("Invalid JWT token")
        raise HTTPException(status_code=401, detail="Invalid token")


  

logger = get_logger(__name__)
security = HTTPBearer(auto_error=False)


def validate_token(token: str) -> dict:
    """
    Validate token using Supabase Auth and return user info dict.
    """
    try:
        user_response = supabase_client.service_client.auth.get_user(token)
        if user_response.user:
            return {
                "valid": True,
                "user_id": user_response.user.id,
                "email": user_response.user.email
            }
        else:
            return {"valid": False}
    except Exception as e:
        logger.error(f"Supabase token validation exception: {str(e)}")
        return {"valid": False}


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[str]:
    """
    Validates token and returns authenticated user_id if valid.
    """
    if not credentials:
        logger.debug("No credentials provided")
        return None

    token = credentials.credentials
    result = validate_token(token)

    if not result["valid"]:
        logger.warning("Invalid Supabase token")
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user_id = result["user_id"]
    logger.info(f"Authenticated Supabase user_id: {user_id}")
    return user_id


async def get_authenticated_user(
    current_user: Optional[str] = Depends(get_current_user)
) -> str:
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return current_user
class PermissionChecker:
    """
    Dummy permission checker (extend in future).
    """
    def __init__(self, required_permissions: list = None):
        self.required_permissions = required_permissions or []

    async def __call__(self, current_user: str = Depends(get_authenticated_user)) -> str:
        # Future: validate user's actual roles/permissions
        return current_user


require_teacher_permissions = PermissionChecker(["create_lessons", "view_lessons"])
require_admin_permissions = PermissionChecker(["admin_access"])


# Services
async def get_lesson_service():
    from app.services.lesson_service import lesson_service
    return lesson_service

async def get_storage_service():
    from app.services.storage_service import storage_service
    return storage_service
