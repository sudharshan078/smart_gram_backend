from fastapi import APIRouter, Depends, Query, HTTPException
from services.user_service import search_users, get_user_profile, update_user_profile
from utils.jwt import verify_token
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/users", tags=["users"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

async def get_current_user(token: str = Depends(oauth2_scheme)):
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload.get("sub")

class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    avatar: Optional[str] = None

@router.get("/search")
async def search(q: str = Query(..., description="Search query for name or email"), current_user_id: str = Depends(get_current_user)):
    return await search_users(q, current_user_id)

@router.put("/profile")
async def update_profile(req: ProfileUpdateRequest, current_user_id: str = Depends(get_current_user)):
    return await update_user_profile(current_user_id, req.model_dump(exclude_none=True))

@router.get("/{user_id}")
async def get_profile(user_id: str, current_user_id: str = Depends(get_current_user)):
    return await get_user_profile(user_id)
