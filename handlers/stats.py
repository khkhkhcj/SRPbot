from aiogram import Router, F
from aiogram.types import Message
from datetime import date

from database.db import get_user_shifts, get_monthly_stats, get_user
from keyboards.kb import main_menu_admin, main_menu_dealer

router = Router()


@router.message(F.text == "📊 Моя статистика")
async def my_stats(message: Message):
    user_id = message.from_user.id
    today = date.today()
    month = today.strftime("%Y-%m")
    month_name = today.strftime("%B %Y")

    shifts = await get_user_shifts(user_id, month)

    if not shifts:
        await message.answer(f"📊 В этом месяце ({month_name}) у тебя нет смен.")
        return

    lines = [f"📊 <b>Твои смены за {month_name}:</b>\n"]
    for s in shifts:
        d = date.fromisoformat(s["shift_date"])
        lines.append(f"• {d.strftime('%d.%m')} ({['Пн','Вт','Ср','Чт','Пт','Сб','Вс'][d.weekday()]})")

    lines.append(f"\n<b>Итого: {len(shifts)} смен</b>")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(F.text == "📊 Статистика всех")
async def all_stats(message: Message):
    user = await get_user(message.from_user.id)
    if not user or user["role"] != "admin":
        return

    today = date.today()
    month = today.strftime("%Y-%m")
    month_name = today.strftime("%B %Y")

    stats = await get_monthly_stats(month)

    lines = [f"📊 <b>Статистика за {month_name}:</b>\n"]
    for i, row in enumerate(stats, 1):
        name = row["full_name"]
        count = row["shift_count"]
        medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
        lines.append(f"{medal} <b>{name}</b> — {count} смен")

    await message.answer("\n".join(lines), parse_mode="HTML")
