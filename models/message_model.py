from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class MessageModel(BaseModel):
    id: Optional[str] = Field(alias="_id", default=None)
    chat_id: str
    sender_id: str
    content: str
    type: str = "text"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    status: str = "sent"
