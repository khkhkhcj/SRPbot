from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message

from db.database import upsert_user, is_admin
from keyboards.keyboards import main_menu_kb

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    user = message.from_user
    await upsert_user(user.id, user.username or "", user.full_name or "")
    admin = await is_admin(user.id)

    role = "👑 Главный дилер" if admin else "🃏 Дилер"
    await message.answer(
        f"👋 Привет, {user.first_name}!\n"
        f"Роль: {role}\n\n"
        f"Выбери действие в меню ниже:",
        reply_markup=main_menu_kb(admin)
    )


@router.message(F.text == "◀️ Назад")
async def go_back(message: Message):
    admin = await is_admin(message.from_user.id)
    await message.answer("Главное меню:", reply_markup=main_menu_kb(admin))
