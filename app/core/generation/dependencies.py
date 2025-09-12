from typing import Dict, Any
from fastapi import Request, Depends

from app.core.generation.auth import get_current_user_from_request


async def get_current_user(request: Request) -> Dict[str, Any]:
    """
    FastAPI dependency to get current authenticated user
    
    Args:
        request: FastAPI request object
        
    Returns:
        Dict containing user information
    """
    return await get_current_user_from_request(request)