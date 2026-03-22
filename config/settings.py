import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI WhatsApp Clone"
    MONGO_URI: str = os.getenv(
        "MONGO_URI",
        "mongodb+srv://palasaabhinav1724:Abhinav1908@cluster0.yx9xezp.mongodb.net/?retryWrites=true&w=majority"
    )
    DATABASE_NAME: str = "whatsapp_clone"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super_secret_jwt_key_here")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7 # 7 days
    
    class Config:
        env_file = ".env"

settings = Settings()
