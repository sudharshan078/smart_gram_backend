from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from services.ai_service import (
    summarize_chat,
    generate_smart_replies,
    detect_sentiment,
    translate_text,
    detect_reminder,
    process_reminder,
    get_chat_messages,
    suggest_emojis,
    process_notes,
    rewrite_message,
    predict_next_text,
    ai_assistant,
    delayed_auto_reply,
    generate_context_reply,
)
from services.scheduler_service import schedule_reminder
from config.db import get_database
from datetime import datetime

router = APIRouter(prefix="/ai", tags=["ai"])


# ─────────────────────────────────────────────
# REQUEST MODELS
# ─────────────────────────────────────────────

class TextRequest(BaseModel):
    text: str
    target_lang: str = "en"

class ProcessMessageRequest(BaseModel):
    text: str
    user_id: str
    chat_id: Optional[str] = None

class AssistantRequest(BaseModel):
    user_id: str
    chat_id: str
    message: str

class AutoReplyRequest(BaseModel):
    chat_id: str
    sender_id: str
    receiver_id: str
    text: str

class RewriteRequest(BaseModel):
    text: str

class PredictRequest(BaseModel):
    chat_id: str
    text: str

# ─────────────────────────────────────────────
# CORE AI FEATURES
# ─────────────────────────────────────────────

@router.post("/summarize/{chat_id}")
async def summarize(chat_id: str):
    return {"summary": await summarize_chat(chat_id)}


@router.get("/smart-reply/{chat_id}")
async def smart_reply(chat_id: str):
    replies = await generate_smart_replies(chat_id)
    return {"replies": replies}


@router.get("/sentiment/{chat_id}")
async def sentiment(chat_id: str):
    return await detect_sentiment(chat_id)


# ─────────────────────────────────────────────
# TRANSLATION
# ─────────────────────────────────────────────

@router.post("/translate-message")
async def translate_message(req: TextRequest):
    translated = await translate_text(req.text, req.target_lang)
    return {"original": req.text, "translated": translated, "target_lang": req.target_lang}


@router.post("/translate-chat/{chat_id}")
async def translate_chat(chat_id: str, target_lang: str = "en"):
    messages = await get_chat_messages(chat_id)
    result = []
    for msg in messages:
        result.append({"original": msg, "translated": await translate_text(msg, target_lang)})
    return {"messages": result}


# ─────────────────────────────────────────────
# EMOJI SUGGESTIONS
# ─────────────────────────────────────────────

@router.post("/emoji-suggestions")
async def emoji_suggestions_text(req: TextRequest):
    emojis = await suggest_emojis(req.text)
    return {"emojis": emojis}


@router.get("/emoji-suggestions/{chat_id}")
async def emoji_suggestions_chat(chat_id: str):
    messages = await get_chat_messages(chat_id)
    if not messages:
        return {"emojis": ["🙂"]}
    emojis = await suggest_emojis(messages[-1])
    return {"message": messages[-1], "emojis": emojis}


# ─────────────────────────────────────────────
# REMINDERS
# ─────────────────────────────────────────────

@router.post("/detect-reminder")
async def detect(req: TextRequest):
    return await detect_reminder(req.text)


@router.post("/process-message")
async def process_message(req: ProcessMessageRequest):
    reminder = await process_reminder(req.text, req.user_id)
    if reminder:
        schedule_reminder(reminder)
    notes = []
    if req.chat_id:
        notes = await process_notes(req.text, req.user_id, req.chat_id)
    return {"message": "processed", "reminder": reminder, "notes": notes}


@router.get("/reminders/{user_id}")
async def get_reminders(user_id: str):
    db = get_database()
    cursor = db.reminders.find({"user_id": user_id}).sort("date", -1)
    reminders = await cursor.to_list(100)
    for r in reminders:
        r["id"] = str(r["_id"])
        del r["_id"]
    return {"reminders": reminders}


# ─────────────────────────────────────────────
# NOTES
# ─────────────────────────────────────────────

@router.get("/notes/{chat_id}")
async def get_notes(chat_id: str):
    db = get_database()
    cursor = db.notes.find({"chat_id": chat_id}).sort("_id", -1)
    notes = await cursor.to_list(100)
    for n in notes:
        n["id"] = str(n["_id"])
        del n["_id"]
    return {"notes": notes}


# ─────────────────────────────────────────────
# MESSAGE REWRITER
# ─────────────────────────────────────────────

@router.post("/rewrite")
async def rewrite(req: RewriteRequest):
    styles = await rewrite_message(req.text)
    return {"original": req.text, "rewrites": styles}


# ─────────────────────────────────────────────
# TEXT PREDICTION (SMART COMPOSE)
# ─────────────────────────────────────────────

@router.post("/predict-text")
async def predict_text(req: PredictRequest):
    suggestion = await predict_next_text(req.chat_id, req.text)
    return {"input": req.text, "suggestion": suggestion}


# ─────────────────────────────────────────────
# AI PERSONAL ASSISTANT
# ─────────────────────────────────────────────

@router.post("/assistant")
async def assistant(req: AssistantRequest):
    result = await ai_assistant(req.user_id, req.chat_id, req.message)
    return result


# ─────────────────────────────────────────────
# AUTO REPLY
# ─────────────────────────────────────────────

@router.post("/auto-reply")
async def auto_reply(req: AutoReplyRequest, bg: BackgroundTasks):
    bg.add_task(delayed_auto_reply, req.chat_id, req.sender_id, req.receiver_id, req.text)
    return {"message": "auto-reply scheduled"}


@router.post("/set-status")
async def set_user_status(user_id: str, status: str, auto_reply: bool = False, delay_seconds: int = 180):
    db = get_database()
    await db.user_status.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "status": status, "auto_reply": auto_reply, "delay_seconds": delay_seconds}},
        upsert=True
    )
    return {"message": "Status updated"}


@router.get("/status/{user_id}")
async def get_user_status(user_id: str):
    db = get_database()
    doc = await db.user_status.find_one({"user_id": user_id})
    if not doc:
        return {"status": "available", "auto_reply": False}
    doc["id"] = str(doc["_id"])
    del doc["_id"]
    return doc