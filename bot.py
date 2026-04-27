import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import BOT_TOKEN
from db.database import init_db
from handlers import common, admin, dealer, schedule
from utils.scheduler import setup_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")

    await init_db()

    # Register routers
    dp.include_router(admin.router)
    dp.include_router(dealer.router)
    dp.include_router(schedule.router)
    dp.include_router(common.router)

    setup_scheduler(scheduler, bot)
    scheduler.start()

    logger.info("Bot started!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
