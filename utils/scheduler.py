from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from aiogram import Bot

from config import GROUP_CHAT_ID, DEFAULT_HOUR, DEFAULT_MINUTE
from database.db import get_setting
from keyboards.kb import week_schedule_keyboard


async def send_daily_poll(bot: Bot):
    """Отправляет ежедневный опрос в групповой чат"""
    enabled = await get_setting("enabled")
    if enabled != "1":
        return

    if not GROUP_CHAT_ID:
        print("⚠️ GROUP_CHAT_ID не настроен — рассылка пропущена")
        return

    try:
        text, kb = await week_schedule_keyboard()
        await bot.send_message(
            chat_id=GROUP_CHAT_ID,
            text=text,
            reply_markup=kb,
            parse_mode="HTML"
        )
    except Exception as e:
        print(f"❌ Ошибка при отправке рассылки: {e}")


async def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    # Читаем время из БД
    hour = int(await get_setting("hour") or DEFAULT_HOUR)
    minute = int(await get_setting("minute") or DEFAULT_MINUTE)

    scheduler.add_job(
        send_daily_poll,
        trigger=CronTrigger(hour=hour, minute=minute),
        args=[bot],
        id="daily_poll",
        replace_existing=True
    )

    print(f"⏰ Планировщик настроен на {hour}:{str(minute).zfill(2)} UTC")
    return scheduler
