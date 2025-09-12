from typing import Dict, Any
from jose import jwt, JWTError, ExpiredSignatureError
from fastapi import HTTPException, status, Request

from app.utils.supabase_auth import sign_in_with_password
from app.config import settings


async def authenticate_user(email: str, password: str) -> Dict[str, Any]:
    """
    Authenticate user with email and password
    
    Args:
        email: User email
        password: User password
        
    Returns:
        Dict containing authentication result
        
    Raises:
        HTTPException: If authentication fails
    """
    result = await sign_in_with_password(email, password)

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail=f"Login failed: {result['error']}"
        )

    return {
        "message": "User logged in successfully",
        "access_token": result["access_token"]
    }


def extract_token_from_header(auth_header: str) -> str:
    """
    Extract JWT token from Authorization header
    
    Args:
        auth_header: Authorization header value
        
    Returns:
        JWT token string
        
    Raises:
        HTTPException: If header is invalid
    """
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return auth_header.split(" ")[1]


def decode_and_validate_token(token: str) -> Dict[str, Any]:
    """
    Decode JWT token and validate user information
    
    Args:
        token: JWT token string
        
    Returns:
        Dict containing user information
        
    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"]
        )

        email_verified = payload["user_metadata"].get("email_verified")
        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Invalid token: no user ID found"
            )

        if not email_verified:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Email not verified"
            )

        return {"user_id": user_id, "email_verified": email_verified}

    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Token has expired"
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail=f"Token error: {str(e)}"
        )


async def get_current_user_from_request(request: Request) -> Dict[str, Any]:
    """
    Extract and validate user from request
    
    Args:
        request: FastAPI request object
        
    Returns:
        Dict containing user information
    """
    auth_header = request.headers.get("Authorization")
    token = extract_token_from_header(auth_header)
    return decode_and_validate_token(token)