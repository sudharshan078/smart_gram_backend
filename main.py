import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from config.db import connect_to_mongo, close_mongo_connection
from contextlib import asynccontextmanager

from routes import auth_routes, user_routes, chat_routes, message_routes, media_routes, ai_routes
from ws_manager import ws_routes
from services.scheduler_service import start_scheduler

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    start_scheduler()
    yield
    await close_mongo_connection()

app = FastAPI(title="AI WhatsApp Clone API", lifespan=lifespan)

# CORS — must be before routers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
os.makedirs("uploads/images", exist_ok=True)
os.makedirs("uploads/videos", exist_ok=True)
os.makedirs("uploads/audio", exist_ok=True)
os.makedirs("uploads/files", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Routers
app.include_router(auth_routes.router)
app.include_router(user_routes.router)
app.include_router(ws_routes.router)
app.include_router(chat_routes.router)
app.include_router(message_routes.router)
app.include_router(media_routes.router)
app.include_router(ai_routes.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to AI WhatsApp Clone API"}
