from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart

from config import ADMIN_IDS
from database.db import upsert_user, get_user
from keyboards.kb import main_menu_admin, main_menu_dealer

router = Router()


async def send_main_menu(message: Message, user_id: int):
    user = await get_user(user_id)
    is_admin = user and user["role"] == "admin"

    if is_admin:
        await message.answer(
            "👋 Привет, Boss! Выбери действие:",
            reply_markup=main_menu_admin()
        )
    else:
        await message.answer(
            "👋 Привет! Выбери действие:",
            reply_markup=main_menu_dealer()
        )


@router.message(CommandStart())
async def cmd_start(message: Message):
    user = message.from_user
    role = "admin" if user.id in ADMIN_IDS else "dealer"

    await upsert_user(
        user_id=user.id,
        username=user.username or "",
        full_name=user.full_name,
        role=role
    )

    await send_main_menu(message, user.id)
