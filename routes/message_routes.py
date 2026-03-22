from fastapi import APIRouter, Depends, HTTPException
from routes.user_routes import get_current_user
from config.db import get_database
from bson import ObjectId

router = APIRouter(prefix="/messages", tags=["messages"])

@router.get("/{chat_id}")
async def get_messages(chat_id: str, limit: int = 50, skip: int = 0, current_user_id: str = Depends(get_current_user)):
    db = get_database()
    
    chat = await db["chats"].find_one({"_id": ObjectId(chat_id)})
    if not chat or current_user_id not in chat.get("participants", []):
         raise HTTPException(status_code=403, detail="Not a participant")
         
    cursor = db["messages"].find({"chat_id": chat_id}).sort("timestamp", -1).skip(skip).limit(limit)
    messages = await cursor.to_list(length=limit)
    
    for msg in messages:
        msg["id"] = str(msg["_id"])
        del msg["_id"]
        
    return messages[::-1]
