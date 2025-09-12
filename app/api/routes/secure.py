"""
Authentication API routes
"""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from typing import Dict, Any

from app.core.generation.auth import authenticate_user
from app.core.generation.dependencies  import get_current_user

router = APIRouter()


@router.post("/login")
async def login(email: str, password: str) -> JSONResponse:
    """
    User login endpoint
    """
    result = await authenticate_user(email, password)
    return JSONResponse(content=result)


@router.get("/secure-endpoint")
async def secure_endpoint(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, str]:
    """
    Protected endpoint requiring authentication
    """
    return {"message": f"User email verified: {user['email_verified']}"}