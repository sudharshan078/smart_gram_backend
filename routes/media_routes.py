from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from routes.user_routes import get_current_user
from ws_manager.connection_manager import manager
from config.db import get_database
from models.message_model import MessageModel
import os
import shutil
from uuid import uuid4

router = APIRouter(prefix="/media", tags=["media"])

UPLOAD_DIRS = {
    "image": "uploads/images",
    "video": "uploads/videos",
    "audio": "uploads/audio",
    "file": "uploads/files"
}

@router.post("/upload")
async def upload_media(
    chat_id: str = Form(...),
    type: str = Form(...),
    file: UploadFile = File(...),
    current_user_id: str = Depends(get_current_user)
):
    if type not in UPLOAD_DIRS:
        raise HTTPException(status_code=400, detail="Invalid media type")
        
    db = get_database()
    from bson import ObjectId
    try:
        chat_obj_id = ObjectId(chat_id)
        chat = await db["chats"].find_one({"_id": chat_obj_id})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid chat ID")
        
    if not chat or current_user_id not in chat.get("participants", []):
         raise HTTPException(status_code=403, detail="Not a participant")

    ext = os.path.splitext(file.filename)[1]
    filename = f"{uuid4().hex}{ext}"
    filepath = os.path.join(UPLOAD_DIRS[type], filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    file_url = f"/{filepath}" 
    
    new_message = MessageModel(
        chat_id=chat_id,
        sender_id=current_user_id,
        content=file_url,
        type=type,
        status="sent"
    )
    
    msg_dict = new_message.model_dump(by_alias=True, exclude={"id"})
    result = await db["messages"].insert_one(msg_dict)
    msg_dict["_id"] = str(result.inserted_id)
    msg_dict["timestamp"] = msg_dict["timestamp"].isoformat()
    
    receivers = chat.get("participants", [])
    for receiver_id in receivers:
        if str(receiver_id) != current_user_id:
            await manager.send_personal_message(msg_dict, str(receiver_id))
            
    return msg_dict
