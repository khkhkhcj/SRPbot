from datetime import date, timedelta
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from db.database import (
    upsert_user, is_admin, get_shifts_for_date, get_day_limit,
    get_day_closed, is_user_signed, sign_user, unsign_user,
    get_user_shifts_month
)
from keyboards.keyboards import main_menu_kb, week_schedule_kb

router = Router()


def format_today_list(users, count, limit, is_closed) -> str:
    today_str = date.today().strftime("%d.%m.%Y")
    lines = [f"👥 Кто работает сегодня ({today_str}):\n"]
    if users:
        for i, u in enumerate(users, 1):
            name = u["full_name"] or u["username"] or "Неизвестный"
            lines.append(f"{i}. {name}")
    else:
        lines.append("Пока никто не записался")

    status = "🔒 Запись закрыта" if (is_closed or count >= limit) else f"📋 Мест: {limit - count} из {limit}"
    lines.append(f"\n{status}")
    return "\n".join(lines)


@router.message(F.text == "👥 Кто работает сегодня")
async def show_today(message: Message):
    await upsert_user(message.from_user.id, message.from_user.username or "", message.from_user.full_name or "")
    today = date.today().strftime("%Y-%m-%d")
    users = await get_shifts_for_date(today)
    limit = await get_day_limit(today)
    is_closed = await get_day_closed(today)
    text = format_today_list(users, len(users), limit, is_closed)
    await message.answer(text)


@router.message(F.text == "📅 Моё расписание")
async def show_my_schedule(message: Message):
    await upsert_user(message.from_user.id, message.from_user.username or "", message.from_user.full_name or "")
    user_id = message.from_user.id
    today = date.today()
    lines = ["📅 Твоё расписание на 7 дней:\n"]

    for i in range(7):
        day = today + timedelta(days=i)
        date_str = day.strftime("%Y-%m-%d")
        day_label = day.strftime("%a %d %b").capitalize()
        signed = await is_user_signed(user_id, date_str)
        mark = "✅" if signed else "—"
        lines.append(f"{mark} {day_label}")

    await message.answer("\n".join(lines))


@router.message(F.text == "📊 Моя статистика")
async def show_my_stats(message: Message):
    await upsert_user(message.from_user.id, message.from_user.username or "", message.from_user.full_name or "")
    user_id = message.from_user.id
    today = date.today()

    # Текущий месяц
    shifts_this = await get_user_shifts_month(user_id, today.year, today.month)
    # Прошлый месяц
    if today.month == 1:
        prev_year, prev_month = today.year - 1, 12
    else:
        prev_year, prev_month = today.year, today.month - 1
    shifts_prev = await get_user_shifts_month(user_id, prev_year, prev_month)

    month_name = today.strftime("%B %Y")
    prev_month_name = date(prev_year, prev_month, 1).strftime("%B %Y")

    text = (
        f"📊 Твоя статистика:\n\n"
        f"📅 {month_name}: {len(shifts_this)} смен(ы)\n"
        f"📅 {prev_month_name}: {len(shifts_prev)} смен(ы)"
    )
    await message.answer(text)


# ── Callbacks для записи из группового чата ────────────

@router.callback_query(F.data.startswith("sign_"))
async def cb_sign(callback: CallbackQuery):
    user = callback.from_user
    await upsert_user(user.id, user.username or "", user.full_name or "")
    date_str = callback.data.replace("sign_", "")

    is_closed = await get_day_closed(date_str)
    if is_closed:
        await callback.answer("🔒 Запись на этот день закрыта", show_alert=True)
        return

    success = await sign_user(user.id, date_str)
    if success:
        await callback.answer("✅ Записан!")
    else:
        await callback.answer("❌ Мест нет, запись закрыта", show_alert=True)
        return

    # Обновляем сообщение с расписанием
    kb = await week_schedule_kb(user.id)
    await callback.message.edit_reply_markup(reply_markup=kb)


@router.callback_query(F.data.startswith("unsign_"))
async def cb_unsign(callback: CallbackQuery):
    user = callback.from_user
    await upsert_user(user.id, user.username or "", user.full_name or "")
    date_str = callback.data.replace("unsign_", "")

    await unsign_user(user.id, date_str)
    await callback.answer("❎ Запись отменена")

    kb = await week_schedule_kb(user.id)
    await callback.message.edit_reply_markup(reply_markup=kb)


@router.callback_query(F.data == "refresh_schedule")
async def cb_refresh(callback: CallbackQuery):
    await upsert_user(callback.from_user.id, callback.from_user.username or "", callback.from_user.full_name or "")
    kb = await week_schedule_kb(callback.from_user.id)
    await callback.message.edit_reply_markup(reply_markup=kb)
    await callback.answer("🔄 Обновлено!")


@router.callback_query(F.data == "closed")
async def cb_closed(callback: CallbackQuery):
    await callback.answer("🔒 Запись закрыта", show_alert=True)
