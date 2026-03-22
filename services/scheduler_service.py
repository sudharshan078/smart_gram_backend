from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime
from config.db import get_database

scheduler = AsyncIOScheduler()


def start_scheduler():
    scheduler.start()


def schedule_reminder(reminder):
    try:
        run_time = datetime.strptime(
            reminder["date"] + " " + reminder["time"],
            "%Y-%m-%d %H:%M"
        )

        scheduler.add_job(
            send_notification,
            "date",
            run_date=run_time,
            args=[reminder]
        )
    except Exception as e:
        print(f"Failed to schedule reminder: {e}")


async def send_notification(reminder):
    print(f"⏰ Reminder: {reminder['task']}")
    db = get_database()
    if db:
        try:
            from bson import ObjectId
            await db.reminders.update_one(
                {"task": reminder["task"], "user_id": reminder["user_id"]},
                {"$set": {"status": "completed"}}
            )
        except:
            pass