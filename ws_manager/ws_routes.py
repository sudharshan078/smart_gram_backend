from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ws_manager.connection_manager import manager
from config.db import get_database
from models.message_model import MessageModel
from bson import ObjectId
import json
from datetime import datetime

router = APIRouter(tags=["websocket"])

@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(websocket, user_id)
    db = get_database()
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            msg_type = message_data.get("type", "text")
            
            # Handle typing indicator events
            if msg_type == "typing_start" or msg_type == "typing_stop":
                chat_id = message_data.get("chat_id")
                if chat_id:
                    try:
                        chat = await db["chats"].find_one({"_id": ObjectId(chat_id)})
                        if chat:
                            typing_event = {
                                "type": msg_type,
                                "chat_id": chat_id,
                                "user_id": user_id
                            }
                            for pid in chat.get("participants", []):
                                if str(pid) != user_id:
                                    await manager.send_personal_message(typing_event, str(pid))
                    except:
                        pass
                continue
            
            # Normal message
            new_message = MessageModel(
                chat_id=message_data["chat_id"],
                sender_id=user_id,
                content=message_data["content"],
                type=msg_type,
                status="sent"
            )
            
            msg_dict = new_message.model_dump(by_alias=True, exclude={"id"})
            result = await db["messages"].insert_one(msg_dict)
            msg_dict["_id"] = str(result.inserted_id)
            msg_dict["timestamp"] = msg_dict["timestamp"].isoformat()
            
            # Update chat's updated_at for sorting
            try:
                await db["chats"].update_one(
                    {"_id": ObjectId(message_data["chat_id"])},
                    {"$set": {"updated_at": datetime.utcnow()}}
                )
            except:
                pass
            
            # Send to all participants (including sender for ID sync)
            chat = await db["chats"].find_one({"_id": ObjectId(message_data["chat_id"])})
            if chat:
                receivers = chat.get("participants", [])
                for receiver_id in receivers:
                    if str(receiver_id) != user_id:
                        await manager.send_personal_message(msg_dict, str(receiver_id))
                # Send back to sender with the real DB id
                await manager.send_personal_message({**msg_dict, "type": "message_ack"}, user_id)
                    
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        if db is not None:
             await db["users"].update_one(
                 {"_id": ObjectId(user_id)},
                 {"$set": {"status": "offline", "last_seen": datetime.utcnow()}}
             )
             # Broadcast offline status to connected users
             all_connections = list(manager.active_connections.keys())
             for uid in all_connections:
                 if uid != user_id:
                     await manager.send_personal_message({
                         "type": "status_change",
                         "user_id": user_id,
                         "status": "offline"
                     }, uid)
