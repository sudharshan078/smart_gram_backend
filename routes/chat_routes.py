from fastapi import APIRouter, Depends, HTTPException
from services.chat_service import create_chat, create_group, add_member, remove_member, get_user_chats
from routes.user_routes import get_current_user
from pydantic import BaseModel
from typing import List

router = APIRouter(prefix="/chats", tags=["chats"])

class CreateChatRequest(BaseModel):
    user_id: str

class CreateGroupRequest(BaseModel):
    name: str
    participants: List[str]

class MemberActionRequest(BaseModel):
    user_id: str

@router.post("/create")
async def api_create_chat(req: CreateChatRequest, current_user_id: str = Depends(get_current_user)):
    return await create_chat(current_user_id, req.user_id)

@router.post("/group/create")
async def api_create_group(req: CreateGroupRequest, current_user_id: str = Depends(get_current_user)):
    return await create_group(current_user_id, req.name, req.participants)

@router.post("/group/{chat_id}/add")
async def api_add_member(chat_id: str, req: MemberActionRequest, current_user_id: str = Depends(get_current_user)):
    return await add_member(chat_id, current_user_id, req.user_id)

@router.post("/group/{chat_id}/remove")
async def api_remove_member(chat_id: str, req: MemberActionRequest, current_user_id: str = Depends(get_current_user)):
    return await remove_member(chat_id, current_user_id, req.user_id)

@router.get("/")
async def api_get_chats(current_user_id: str = Depends(get_current_user)):
    return await get_user_chats(current_user_id)
