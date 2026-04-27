from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from datetime import date

from database.db import (
    get_shift, add_shift, cancel_shift,
    get_shifts_for_date, get_day_settings, get_user, upsert_user
)
from keyboards.kb import my_schedule_keyboard, week_schedule_keyboard
from config import ADMIN_IDS

router = Router()

DAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = ["янв", "фев", "мар", "апр", "май", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]


def fmt(date_str: str) -> str:
    d = date.fromisoformat(date_str)
    return f"{DAYS_RU[d.weekday()]} {d.day} {MONTHS_RU[d.month - 1]}"


# ───── МОЁ РАСПИСАНИЕ ─────

@router.message(F.text == "📅 Моё расписание")
async def my_schedule(message: Message):
    user = message.from_user
    await upsert_user(user.id, user.username or "", user.full_name)
    text, kb = await my_schedule_keyboard(user.id)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


# ───── КТО РАБОТАЕТ СЕГОДНЯ ─────

@router.message(F.text == "👥 Кто работает сегодня")
async def who_today(message: Message):
    today = date.today().isoformat()
    shifts = await get_shifts_for_date(today)

    if not shifts:
        await message.answer("😴 Сегодня никто не записан.")
        return

    lines = [f"👥 <b>Сегодня работают ({len(shifts)} чел.):</b>\n"]
    for i, s in enumerate(shifts, 1):
        name = s["full_name"]
        lines.append(f"{i}. {name}")

    await message.answer("\n".join(lines), parse_mode="HTML")


# ───── ЗАПИСАТЬСЯ НА СМЕНУ ─────

@router.callback_query(F.data.startswith("shift_"))
async def sign_up(callback: CallbackQuery):
    date_str = callback.data.replace("shift_", "")
    user = callback.from_user

    # Авторегистрация если не зарегистрирован
    role = "admin" if user.id in ADMIN_IDS else "dealer"
    await upsert_user(user.id, user.username or "", user.full_name, role)

    # Проверка: день не в прошлом
    if date.fromisoformat(date_str) < date.today():
        await callback.answer("❌ Нельзя записаться на прошедший день", show_alert=True)
        return

    # Проверка настроек дня
    day_cfg = await get_day_settings(date_str)
    if day_cfg["is_closed"]:
        await callback.answer("🔒 Запись на этот день закрыта администратором", show_alert=True)
        return

    shifts = await get_shifts_for_date(date_str)
    if len(shifts) >= day_cfg["limit_seats"]:
        await callback.answer("😔 Все места заняты!", show_alert=True)
        return

    # Проверка: уже записан?
    existing = await get_shift(user.id, date_str)
    if existing:
        await callback.answer("✅ Ты уже записан на этот день", show_alert=True)
        return

    await add_shift(user.id, date_str)
    await callback.answer(f"✅ Записался на {fmt(date_str)}!", show_alert=True)

    # Обновляем сообщение
    await _refresh_message(callback)


# ───── ОТМЕНИТЬ ЗАПИСЬ ─────

@router.callback_query(F.data.startswith("unshift_"))
async def cancel_signup(callback: CallbackQuery):
    date_str = callback.data.replace("unshift_", "")
    user = callback.from_user

    if date.fromisoformat(date_str) < date.today():
        await callback.answer("❌ Нельзя отменить прошедший день", show_alert=True)
        return

    existing = await get_shift(user.id, date_str)
    if not existing:
        await callback.answer("Ты не был записан на этот день", show_alert=True)
        return

    await cancel_shift(user.id, date_str)
    await callback.answer(f"❌ Запись на {fmt(date_str)} отменена", show_alert=True)

    await _refresh_message(callback)


# ───── ДЕНЬ ЗАПОЛНЕН ─────

@router.callback_query(F.data.startswith("full_"))
async def day_full(callback: CallbackQuery):
    date_str = callback.data.replace("full_", "")
    await callback.answer(f"🔒 На {fmt(date_str)} мест нет", show_alert=True)


# ───── ОБНОВЛЕНИЕ СООБЩЕНИЯ ─────

async def _refresh_message(callback: CallbackQuery):
    """Обновляет сообщение с расписанием после нажатия кнопки"""
    # Определяем контекст: личка или группа
    chat_id = callback.message.chat.id
    is_private = callback.message.chat.type == "private"

    if is_private:
        text, kb = await my_schedule_keyboard(callback.from_user.id)
    else:
        text, kb = await week_schedule_keyboard(callback.from_user.id)

    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass  # Сообщение не изменилось — игнорируем
