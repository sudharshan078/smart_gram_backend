from config.db import get_database
from models.user_model import UserModel
from schemas.user_schema import UserCreate, UserLogin
from utils.hashing import hash_password, verify_password
from utils.jwt import create_access_token
from fastapi import HTTPException
from pydantic import ValidationError

async def register_user(user_data: UserCreate):
    db = get_database()
    users_collection = db["users"]
    
    existing_user = await users_collection.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
        
    hashed_pass = hash_password(user_data.password)
    new_user = UserModel(
        name=user_data.name,
        email=user_data.email,
        password=hashed_pass
    )
    
    user_dict = new_user.model_dump(by_alias=True, exclude={"id"})
    result = await users_collection.insert_one(user_dict)
    user_dict["_id"] = str(result.inserted_id)
    
    return {"message": "User registered successfully", "user_id": str(result.inserted_id)}

async def login_user(user_data: UserLogin):
    db = get_database()
    users_collection = db["users"]
    
    user = await users_collection.find_one({"email": user_data.email})
    if not user:
        raise HTTPException(status_code=400, detail="Invalid credentials")
        
    if not verify_password(user_data.password, user["password"]):
        raise HTTPException(status_code=400, detail="Invalid credentials")
        
    token = create_access_token(data={"sub": str(user["_id"])})
    return {"access_token": token, "token_type": "bearer", "user_id": str(user["_id"])}
