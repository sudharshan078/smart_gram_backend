from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

class ChatModel(BaseModel):
    id: Optional[str] = Field(alias="_id", default=None)
    is_group: bool = False
    participants: List[str] = []
    group_name: Optional[str] = None
    group_admin: Optional[str] = None
    group_icon: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
