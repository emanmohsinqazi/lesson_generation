# app/api/routes/secure.py

from fastapi import APIRouter, Depends
from app.dependencies import get_authenticated_user

router = APIRouter()

@router.get("/secure-endpoint")
async def secure_route(user_id: str = Depends(get_authenticated_user)):
    return {"message": f"Welcome user {user_id}"}
