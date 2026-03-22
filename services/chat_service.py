from config.db import get_database
from models.chat_model import ChatModel
from bson import ObjectId
from fastapi import HTTPException
from datetime import datetime

async def create_chat(user1_id: str, user2_id: str):
    db = get_database()
    chats_collection = db["chats"]
    
    existing_chat = await chats_collection.find_one({
        "is_group": False,
        "participants": {"$all": [user1_id, user2_id], "$size": 2}
    })
    
    if existing_chat:
        existing_chat["id"] = str(existing_chat["_id"])
        del existing_chat["_id"]
        return existing_chat
        
    new_chat = ChatModel(
        is_group=False,
        participants=[user1_id, user2_id]
    )
    chat_dict = new_chat.model_dump(by_alias=True, exclude={"id"})
    result = await chats_collection.insert_one(chat_dict)
    chat_dict["_id"] = str(result.inserted_id)
    chat_dict["id"] = chat_dict["_id"]
    return chat_dict

async def create_group(admin_id: str, name: str, participants: list):
    db = get_database()
    chats_collection = db["chats"]
    if admin_id not in participants:
         participants.append(admin_id)
         
    new_group = ChatModel(
        is_group=True,
        participants=participants,
        group_name=name,
        group_admin=admin_id
    )
    chat_dict = new_group.model_dump(by_alias=True, exclude={"id"})
    result = await chats_collection.insert_one(chat_dict)
    chat_dict["_id"] = str(result.inserted_id)
    chat_dict["id"] = chat_dict["_id"]
    return chat_dict

async def add_member(chat_id: str, admin_id: str, member_id: str):
    db = get_database()
    chat = await db["chats"].find_one({"_id": ObjectId(chat_id)})
    if not chat or not chat.get("is_group"):
        raise HTTPException(status_code=404, detail="Group not found")
    if chat.get("group_admin") != admin_id:
        raise HTTPException(status_code=403, detail="Not admin")
        
    await db["chats"].update_one(
        {"_id": ObjectId(chat_id)},
        {"$addToSet": {"participants": member_id}, "$set": {"updated_at": datetime.utcnow()}}
    )
    return {"message": "Member added"}

async def remove_member(chat_id: str, admin_id: str, member_id: str):
    db = get_database()
    chat = await db["chats"].find_one({"_id": ObjectId(chat_id)})
    if not chat or not chat.get("is_group"):
        raise HTTPException(status_code=404, detail="Group not found")
    if chat.get("group_admin") != admin_id:
        raise HTTPException(status_code=403, detail="Not admin")
        
    await db["chats"].update_one(
        {"_id": ObjectId(chat_id)},
        {"$pull": {"participants": member_id}, "$set": {"updated_at": datetime.utcnow()}}
    )
    return {"message": "Member removed"}

async def get_user_chats(user_id: str):
    db = get_database()
    cursor = db["chats"].find({"participants": user_id}).sort("updated_at", -1)
    chats = await cursor.to_list(length=100)
    
    enriched_chats = []
    for chat in chats:
        chat["id"] = str(chat["_id"])
        del chat["_id"]
        
        # Get last message for this chat
        last_msg_cursor = db["messages"].find(
            {"chat_id": chat["id"]}
        ).sort("timestamp", -1).limit(1)
        last_msgs = await last_msg_cursor.to_list(length=1)
        
        if last_msgs:
            lm = last_msgs[0]
            chat["last_message"] = {
                "content": lm.get("content", ""),
                "type": lm.get("type", "text"),
                "timestamp": lm.get("timestamp", "").isoformat() if hasattr(lm.get("timestamp", ""), "isoformat") else str(lm.get("timestamp", "")),
                "sender_id": lm.get("sender_id", "")
            }
        else:
            chat["last_message"] = None
        
        # Resolve participant names for private chats
        if not chat.get("is_group"):
            other_id = None
            for pid in chat.get("participants", []):
                if pid != user_id:
                    other_id = pid
                    break
            if other_id:
                try:
                    other_user = await db["users"].find_one(
                        {"_id": ObjectId(other_id)},
                        {"name": 1, "avatar": 1, "status": 1, "email": 1}
                    )
                    if other_user:
                        chat["chat_name"] = other_user.get("name", "Unknown")
                        chat["chat_avatar"] = other_user.get("avatar", "")
                        chat["chat_status"] = other_user.get("status", "offline")
                        chat["chat_email"] = other_user.get("email", "")
                except:
                    chat["chat_name"] = "Unknown"
                    chat["chat_avatar"] = ""
                    chat["chat_status"] = "offline"
            else:
                chat["chat_name"] = "Unknown"
                chat["chat_avatar"] = ""
                chat["chat_status"] = "offline"
        else:
            chat["chat_name"] = chat.get("group_name", "Group")
            chat["chat_avatar"] = chat.get("group_icon", "")
            chat["chat_status"] = "group"
        
        enriched_chats.append(chat)
    
    return enriched_chats
