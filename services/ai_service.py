# services/ai_service.py

import requests
import time
from config.db import get_database

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

OPENROUTER_API_KEY = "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"
MODEL = "arcee-ai/trinity-large-preview:free"

LLM_SENTINELS = {"LLM_ERROR", "LLM_EMPTY", "LLM_FAILED"}


# ─────────────────────────────────────────────
# LLM WRAPPER
# ─────────────────────────────────────────────

def llm(system: str, user: str, temperature: float = 0.1) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": MODEL,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }

    for attempt in range(3):
        try:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=60,
            )

            if r.status_code != 200:
                if r.status_code == 429:
                    time.sleep(2 ** attempt)
                    continue
                return "LLM_ERROR"

            data = r.json()
            choices = data.get("choices")

            if not choices:
                return "LLM_EMPTY"

            content = choices[0].get("message", {}).get("content")

            if not content:
                return "LLM_EMPTY"

            return content.strip()

        except Exception:
            time.sleep(2 ** attempt)

    return "LLM_FAILED"


# ─────────────────────────────────────────────
# FETCH MESSAGES (ASYNC)
# ─────────────────────────────────────────────

async def get_chat_messages(chat_id: str, limit: int = 50):
    db = get_database()

    cursor = db.messages.find(
        {"chat_id": chat_id}
    ).sort("timestamp", -1).limit(limit)

    messages_data = await cursor.to_list(length=limit)

    messages = []

    for msg in messages_data:
        if msg.get("type") == "text":
            messages.append(msg.get("content", ""))

    messages.reverse()  # oldest → newest
    return messages


# ─────────────────────────────────────────────
# SUMMARIZATION (ASYNC)
# ─────────────────────────────────────────────

async def summarize_chat(chat_id: str):
    messages = await get_chat_messages(chat_id)

    if not messages:
        return "No messages available to summarize."

    chat_text = "\n".join(messages)

    system_prompt = """
You are an AI assistant that summarizes chat conversations.

Provide:
- Key points
- Important decisions
- Action items

Keep it short and clear.
"""

    user_prompt = f"""
Summarize this chat:

{chat_text}
"""

    result = llm(system_prompt, user_prompt)

    if result in LLM_SENTINELS:
        return "Failed to generate summary."

    return result


# ─────────────────────────────────────────────
# SMART REPLIES (ASYNC)
# ─────────────────────────────────────────────

async def generate_smart_replies(chat_id: str):
    messages = await get_chat_messages(chat_id)

    if not messages:
        return ["Okay", "Sure"]

    last_message = messages[-1]

    system_prompt = """
You are a smart assistant that suggests short chat replies.

Rules:
- Give 3 short replies
- Keep them casual
- No long sentences
- Format as a list
"""

    user_prompt = f"""
Suggest 3 replies for this message:

"{last_message}"
"""

    result = llm(system_prompt, user_prompt)

    if result in LLM_SENTINELS:
        return ["Okay", "Sure", "Got it"]

    replies = result.split("\n")
    replies = [r.strip("- ").strip() for r in replies if r.strip()]

    return replies[:3]


# ─────────────────────────────────────────────
# SENTIMENT ANALYSIS (ASYNC)
# ─────────────────────────────────────────────

async def detect_sentiment(chat_id: str):
    messages = await get_chat_messages(chat_id, limit=20)

    if not messages:
        return {
            "sentiment": "neutral",
            "confidence": 0.0,
            "summary": "No messages to analyze."
        }

    chat_text = "\n".join(messages[-10:])

    system_prompt = """
You are a sentiment analysis assistant.

Analyze the overall sentiment/mood of the conversation.

Respond in EXACTLY this format (no extra text):
SENTIMENT: <positive|negative|neutral|mixed>
CONFIDENCE: <0.0 to 1.0>
SUMMARY: <one sentence describing the mood>
"""

    user_prompt = f"""
Analyze the sentiment of this conversation:

{chat_text}
"""

    result = llm(system_prompt, user_prompt, temperature=0.0)

    if result in LLM_SENTINELS:
        return {
            "sentiment": "neutral",
            "confidence": 0.0,
            "summary": "Could not analyze sentiment."
        }

    # Parse response
    sentiment = "neutral"
    confidence = 0.5
    summary = "Analysis complete."

    for line in result.split("\n"):
        line = line.strip()
        if line.upper().startswith("SENTIMENT:"):
            sentiment = line.split(":", 1)[1].strip().lower()
        elif line.upper().startswith("CONFIDENCE:"):
            try:
                confidence = float(line.split(":", 1)[1].strip())
            except ValueError:
                confidence = 0.5
        elif line.upper().startswith("SUMMARY:"):
            summary = line.split(":", 1)[1].strip()

    return {
        "sentiment": sentiment,
        "confidence": confidence,
        "summary": summary
    }



# ─────────────────────────────────────────────
# TRANSLATION (ASYNC)
# ─────────────────────────────────────────────

async def translate_text(text: str, target_lang: str = "en"):
    if not text:
        return ""

    system_prompt = """
You are a translation engine.

Rules:
- Translate the given text accurately
- Do not explain anything
- Only return translated text
"""

    user_prompt = f"""
Translate this text to {target_lang}:

{text}
"""

    result = llm(system_prompt, user_prompt, temperature=0.0)

    if result in LLM_SENTINELS:
        return text  # fallback

    return result.strip()



# ─────────────────────────────────────────────
# REMINDER DETECTION
# ─────────────────────────────────────────────

async def detect_reminder(text: str):
    if not text:
        return {"has_reminder": False}

    system_prompt = """
You are a reminder extraction assistant.

Extract task, date, and time.

Return ONLY JSON:
{
  "has_reminder": true/false,
  "task": "...",
  "date": "...",
  "time": "..."
}
"""

    user_prompt = f"Message: {text}"

    result = llm(system_prompt, user_prompt, temperature=0.0)

    if result in LLM_SENTINELS:
        return {"has_reminder": False}

    try:
        import json
        return json.loads(result)
    except:
        return {"has_reminder": False}





from datetime import datetime, timedelta

def is_reminder_candidate(text: str):
    keywords = ["tomorrow", "today", "pm", "am", "meeting", "submit", "call"]
    return any(k in text.lower() for k in keywords)


def normalize_reminder(data):
    date = data.get("date", "")
    time = data.get("time", "09:00")

    if "tomorrow" in date.lower():
        date = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    return {
        "task": data.get("task", ""),
        "date": date,
        "time": time
    }


async def process_reminder(text: str, user_id: str):
    if not is_reminder_candidate(text):
        return None

    result = await detect_reminder(text)

    if not result.get("has_reminder"):
        return None

    reminder = normalize_reminder(result)

    db = get_database()

    saved = {
        "user_id": user_id,
        "task": reminder["task"],
        "date": reminder["date"],
        "time": reminder["time"],
        "status": "pending"
    }

    await db.reminders.insert_one(saved)

    return saved

# ─────────────────────────────────────────────
# EMOJI SUGGESTIONS (ASYNC)
# ─────────────────────────────────────────────

async def suggest_emojis(text: str):
    if not text:
        return ["🙂"]

    system_prompt = """
You are an emoji suggestion assistant.

Rules:
- Suggest 5 relevant emojis
- Only return emojis (no text)
- Separate by space

Example:
😂 😄 🤣 😆 😹
"""

    user_prompt = f"Message: {text}"

    result = llm(system_prompt, user_prompt, temperature=0.3)

    if result in LLM_SENTINELS:
        return ["🙂", "👍"]

    # split emojis
    emojis = result.strip().split()

    return emojis[:5]


# ─────────────────────────────────────────────
# AI NOTES EXTRACTION
# ─────────────────────────────────────────────

async def extract_notes_from_text(text: str):
    if not text:
        return []

    system_prompt = """
You are an AI that extracts important notes/tasks from messages.

Rules:
- Extract only meaningful tasks or notes
- Ignore casual chat
- Return JSON list only

Example:
["Buy groceries", "Submit project"]
"""

    user_prompt = f"Message:\n{text}"

    result = llm(system_prompt, user_prompt, temperature=0.2)

    if result in LLM_SENTINELS:
        return []

    try:
        import json
        return json.loads(result)
    except:
        return []


async def process_notes(text: str, user_id: str, chat_id: str):
    notes = await extract_notes_from_text(text)

    if not notes:
        return []

    db = get_database()
    saved_notes = []

    for note in notes:
        doc = {
            "user_id": user_id,
            "chat_id": chat_id,
            "note": note,
            "type": "task",
            "source_message": text,
            "status": "pending"
        }
        await db.notes.insert_one(doc)
        doc["id"] = str(doc["_id"])
        del doc["_id"]
        saved_notes.append(doc)

    return saved_notes



async def generate_context_reply(user_id: str, chat_id: str, incoming_message: str):
    db = get_database()

    status_doc = await db.user_status.find_one({"user_id": user_id})
    status = status_doc.get("status", "available") if status_doc else "available"

    messages = await get_chat_messages(chat_id, limit=5)
    chat_context = "\n".join(messages)

    system_prompt = """
You are an assistant generating auto replies.

Rules:
- Reply based on user status (busy, driving, offline)
- Keep it short (1 line)
- Be natural
"""

    user_prompt = f"""
User status: {status}

Conversation:
{chat_context}

Incoming message:
{incoming_message}

Reply:
"""

    result = llm(system_prompt, user_prompt, temperature=0.5)

    if result in LLM_SENTINELS:
        return "I'll respond soon."

    return result.strip()


import asyncio
from datetime import datetime

async def delayed_auto_reply(chat_id: str, sender_id: str, receiver_id: str, message: str):
    db = get_database()

    # 1. Get user status
    status_doc = await db.user_status.find_one({"user_id": receiver_id})

    if not status_doc:
        return

    if not status_doc.get("auto_reply"):
        return

    status = status_doc.get("status")
    delay = status_doc.get("delay_seconds", 180)

    # Only for busy/offline
    if status not in ["busy", "offline", "driving"]:
        return

    # 2. WAIT (3–5 minutes)
    await asyncio.sleep(delay)

    # 3. CHECK if user already replied
    messages = await db.messages.find({
        "chat_id": chat_id
    }).sort("timestamp", -1).limit(2).to_list(2)

    if not messages:
        return

    last_message = messages[0]

    # If last message is NOT from sender → user replied → cancel
    if last_message["user_id"] != sender_id:
        return

    # 4. Generate AI reply
    reply = await generate_context_reply(receiver_id, chat_id, message)

    # 5. Save auto reply
    auto_msg = {
        "chat_id": chat_id,
        "user_id": receiver_id,
        "content": reply,
        "type": "auto_reply",
        "timestamp": datetime.utcnow()
    }

    await db.messages.insert_one(auto_msg)

    return auto_msg



# ─────────────────────────────────────────────
# AI PERSONAL ASSISTANT (MAIN ENGINE)
# ─────────────────────────────────────────────

async def ai_assistant(user_id: str, chat_id: str, message: str):
    db = get_database()

    # 1. Get chat context
    messages = await get_chat_messages(chat_id, limit=10)
    chat_context = "\n".join(messages)

    # 2. INTENT DETECTION
    system_prompt = """
You are an AI assistant.

Your job:
1. Detect user intent
2. Return ONLY this format:

INTENT: <summarize | translate | reminder | notes | sentiment | reply | general>
"""

    intent_result = llm(system_prompt, message, temperature=0)

    intent = "general"

    if "INTENT:" in intent_result:
        intent = intent_result.split(":")[1].strip().lower()

    # 3. ROUTE TO FEATURES

    if intent == "summarize":
        summary = await summarize_chat(chat_id)
        return {"type": "summary", "data": summary}

    elif intent == "translate":
        translated = await translate_text(message)
        return {"type": "translation", "data": translated}

    elif intent == "reminder":
        reminder = await detect_reminder(message)
        return {"type": "reminder", "data": reminder}

    elif intent == "notes":
        notes = await extract_notes_from_text(message)
        return {"type": "notes", "data": notes}

    elif intent == "sentiment":
        sentiment = await detect_sentiment(chat_id)
        return {"type": "sentiment", "data": sentiment}

    elif intent == "reply":
        replies = await generate_smart_replies(chat_id)
        return {"type": "replies", "data": replies}

    # DEFAULT → GENERAL CHAT (LIKE CHATGPT)

    system_prompt = f"""
You are a helpful assistant.

Conversation:
{chat_context}

Answer user naturally.
"""

    response = llm(system_prompt, message)

    return {"type": "general", "data": response}


# ─────────────────────────────────────────────
# AI TYPING PREDICTION (SMART COMPOSE)
# ─────────────────────────────────────────────

async def predict_next_text(chat_id: str, current_text: str):
    if not current_text:
        return ""

    messages = await get_chat_messages(chat_id, limit=5)
    context = "\n".join(messages)

    system_prompt = """
You are a smart typing assistant.

Rules:
- Predict next part of sentence
- Keep it short (3-6 words)
- Do not repeat input
- Natural continuation only
"""

    user_prompt = f"""
Conversation:
{context}

User is typing:
"{current_text}"

Predict continuation:
"""

    result = llm(system_prompt, user_prompt, temperature=0.4)

    if result in LLM_SENTINELS:
        return ""

    return result.strip()


# ─────────────────────────────────────────────
# CONVERSATION REWRITER
# ─────────────────────────────────────────────

async def rewrite_message(text: str):
    if not text:
        return {}

    system_prompt = """
You are a message rewriting assistant.

Rewrite the given message in different tones.

Return ONLY JSON in this format:
{
  "polite": "...",
  "friendly": "...",
  "funny": "...",
  "professional": "...",
  "emotional": "..."
}
"""

    user_prompt = f"Message: {text}"

    result = llm(system_prompt, user_prompt, temperature=0.6)

    if result in LLM_SENTINELS:
        return {}

    try:
        import json
        return json.loads(result)
    except:
        return {}