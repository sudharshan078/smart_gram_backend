from config.db import get_database
from fastapi import HTTPException
from bson import ObjectId
from datetime import datetime

async def search_users(query: str, current_user_id: str):
    db = get_database()
    users_collection = db["users"]
    
    pipeline = [
        {
            "$match": {
                "$and": [
                    {"_id": {"$ne": ObjectId(current_user_id)}},
                    {"$or": [
                        {"name": {"$regex": query, "$options": "i"}},
                        {"email": {"$regex": query, "$options": "i"}}
                    ]}
                ]
            }
        },
        {
            "$project": {
                "password": 0
            }
        }
    ]
    cursor = users_collection.aggregate(pipeline)
    users = await cursor.to_list(length=50)
    
    for user in users:
        user["id"] = str(user["_id"])
        del user["_id"]
    return users

async def get_user_profile(user_id: str):
    db = get_database()
    users_collection = db["users"]
    
    try:
        obj_id = ObjectId(user_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
        
    user = await users_collection.find_one({"_id": obj_id}, {"password": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    user["id"] = str(user["_id"])
    del user["_id"]
    return user

async def update_user_profile(user_id: str, update_data: dict):
    db = get_database()
    users_collection = db["users"]
    
    if not update_data:
        raise HTTPException(status_code=400, detail="No data to update")
    
    try:
        obj_id = ObjectId(user_id)
    except:
        raise HTTPException(status_code=400, detail="Invalid user ID format")
    
    result = await users_collection.update_one(
        {"_id": obj_id},
        {"$set": update_data}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    return await get_user_profile(user_id)
