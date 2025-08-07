from fastapi import APIRouter, Request, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.utils.supabase_auth import sign_in_with_password
from app.utils.verify_jwt import verify_supabase_jwt
from jose import jwt, JWTError, ExpiredSignatureError
from app.config import settings
from app.secrets import EMAIL, PASSWORD  

router = APIRouter()

@router.post("/login")
async def login(email: str, password: str):
    result = await sign_in_with_password(email, password)

    if result["success"]:
        access_token = result["access_token"]
        print(f" JWT Token: {access_token}")

        return JSONResponse(content={
            "message": "Login successful",
            "access_token": access_token
        })

    raise HTTPException(status_code=401, detail=f"Login failed: {result['error']}")


async def get_current_user(request: Request):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header.split(" ")[1]

    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"]
        )

        email_verified = payload["user_metadata"].get("email_verified")
        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: no user ID found")

        if not email_verified:
            raise HTTPException(status_code=401, detail="Email not verified")

        return {"user_id": user_id, "email_verified": email_verified}

    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except JWTError as e:
        raise HTTPException(status_code=401, detail=f"Token error: {str(e)}")


@router.get("/secure-endpoint")
async def secure_endpoint(user = Depends(get_current_user)):
    return {"message": f"User email verified: {user['email_verified']}"}
