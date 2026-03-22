from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime

class UserModel(BaseModel):
    id: Optional[str] = Field(alias="_id", default=None)
    name: str
    email: EmailStr
    password: str
    avatar: Optional[str] = ""
    bio: Optional[str] = ""
    status: str = "offline"
    last_seen: datetime = Field(default_factory=datetime.utcnow)
