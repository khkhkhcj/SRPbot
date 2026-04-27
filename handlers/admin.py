from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import (
    get_setting, set_setting, set_day_closed, set_day_limit,
    get_all_dealers, delete_user, set_user_role, get_user
)
from keyboards.kb import (
    settings_keyboard, manage_days_keyboard, manage_dealers_keyboard,
    pick_day_keyboard, back_keyboard, main_menu_admin
)

router = Router()

DAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = ["янв", "фев", "мар", "апр", "май", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]


class AdminStates(StatesGroup):
    waiting_time = State()
    waiting_limit = State()
    waiting_limit_date = State()
    waiting_dealer_id = State()
    waiting_delete_id = State()


async def is_admin(user_id: int) -> bool:
    user = await get_user(user_id)
    return user and user["role"] == "admin"


def fmt(date_str: str) -> str:
    from datetime import date
    d = date.fromisoformat(date_str)
    return f"{DAYS_RU[d.weekday()]} {d.day} {MONTHS_RU[d.month - 1]}"


# ───── НАСТРОЙКИ РАССЫЛКИ ─────

@router.message(F.text == "⚙️ Настройки рассылки")
async def settings_menu(message: Message):
    if not await is_admin(message.from_user.id):
        return

    hour = await get_setting("hour")
    minute = await get_setting("minute")
    enabled = await get_setting("enabled")
    status = "✅ включена" if enabled == "1" else "❌ выключена"

    await message.answer(
        f"⚙️ <b>Настройки рассылки</b>\n\n"
        f"🕐 Время: <b>{hour}:{minute.zfill(2)}</b> UTC\n"
        f"Статус: <b>{status}</b>",
        reply_markup=settings_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "set_time")
async def ask_time(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text(
        "🕐 Введи новое время рассылки в формате <b>ЧЧ:ММ</b>\n"
        "Например: <code>08:00</code> или <code>09:30</code>\n\n"
        "⚠️ Время указывается в UTC (Москва = UTC+3)",
        parse_mode="HTML",
        reply_markup=back_keyboard("settings")
    )
    await state.set_state(AdminStates.waiting_time)


@router.message(AdminStates.waiting_time)
async def save_time(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    try:
        parts = message.text.strip().split(":")
        hour, minute = int(parts[0]), int(parts[1])
        assert 0 <= hour <= 23 and 0 <= minute <= 59
    except Exception:
        await message.answer("❌ Неверный формат. Попробуй ещё раз, например: <code>08:30</code>", parse_mode="HTML")
        return

    await set_setting("hour", str(hour))
    await set_setting("minute", str(minute))
    await state.clear()

    await message.answer(
        f"✅ Время рассылки установлено: <b>{hour}:{str(minute).zfill(2)} UTC</b>\n"
        "Перезапусти бота чтобы изменения вступили в силу.",
        parse_mode="HTML",
        reply_markup=main_menu_admin()
    )


@router.callback_query(F.data == "toggle_enabled")
async def toggle_enabled(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    current = await get_setting("enabled")
    new_val = "0" if current == "1" else "1"
    await set_setting("enabled", new_val)
    status = "✅ включена" if new_val == "1" else "❌ выключена"
    await callback.answer(f"Рассылка {status}", show_alert=True)

    hour = await get_setting("hour")
    minute = await get_setting("minute")
    await callback.message.edit_text(
        f"⚙️ <b>Настройки рассылки</b>\n\n"
        f"🕐 Время: <b>{hour}:{minute.zfill(2)}</b> UTC\n"
        f"Статус: <b>{status}</b>",
        reply_markup=settings_keyboard(),
        parse_mode="HTML"
    )


# ───── УПРАВЛЕНИЕ ДНЯМИ ─────

@router.message(F.text == "📆 Управление днями")
async def manage_days(message: Message):
    if not await is_admin(message.from_user.id):
        return
    await message.answer("📆 <b>Управление днями</b>", reply_markup=manage_days_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "manage_days")
async def manage_days_cb(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text("📆 <b>Управление днями</b>", reply_markup=manage_days_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "close_day")
async def close_day_pick(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text(
        "🔒 Выбери день для <b>закрытия</b> записи:",
        reply_markup=pick_day_keyboard("closeday"),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("closeday_"))
async def close_day_confirm(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    date_str = callback.data.replace("closeday_", "")
    await set_day_closed(date_str, True)
    await callback.answer(f"🔒 Запись на {fmt(date_str)} закрыта", show_alert=True)
    await callback.message.edit_text("📆 <b>Управление днями</b>", reply_markup=manage_days_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "open_day")
async def open_day_pick(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text(
        "🔓 Выбери день для <b>открытия</b> записи:",
        reply_markup=pick_day_keyboard("openday"),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("openday_"))
async def open_day_confirm(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    date_str = callback.data.replace("openday_", "")
    await set_day_closed(date_str, False)
    await callback.answer(f"🔓 Запись на {fmt(date_str)} открыта", show_alert=True)
    await callback.message.edit_text("📆 <b>Управление днями</b>", reply_markup=manage_days_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "set_limit")
async def set_limit_pick(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text(
        "✏️ Выбери день для изменения лимита:",
        reply_markup=pick_day_keyboard("setlimit"),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("setlimit_"))
async def set_limit_ask(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    date_str = callback.data.replace("setlimit_", "")
    await state.update_data(limit_date=date_str)
    await state.set_state(AdminStates.waiting_limit)
    await callback.message.edit_text(
        f"✏️ Введи новый лимит мест для <b>{fmt(date_str)}</b>\n"
        f"Например: <code>3</code> или <code>10</code>",
        parse_mode="HTML",
        reply_markup=back_keyboard("manage_days")
    )


@router.message(AdminStates.waiting_limit)
async def save_limit(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    try:
        limit = int(message.text.strip())
        assert 1 <= limit <= 100
    except Exception:
        await message.answer("❌ Введи число от 1 до 100")
        return

    data = await state.get_data()
    date_str = data["limit_date"]
    await set_day_limit(date_str, limit)
    await state.clear()

    await message.answer(
        f"✅ Лимит на <b>{fmt(date_str)}</b> установлен: <b>{limit} мест</b>",
        parse_mode="HTML",
        reply_markup=main_menu_admin()
    )


# ───── УПРАВЛЕНИЕ ДИЛЕРАМИ ─────

@router.message(F.text == "👤 Управление дилерами")
async def manage_dealers(message: Message):
    if not await is_admin(message.from_user.id):
        return
    await message.answer("👤 <b>Управление дилерами</b>", reply_markup=manage_dealers_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "list_dealers")
async def list_dealers(callback: CallbackQuery):
    if not await is_admin(callback.from_user.id):
        return
    dealers = await get_all_dealers()
    if not dealers:
        await callback.message.edit_text("📋 Дилеров нет.", reply_markup=back_keyboard("back_dealers"))
        return

    lines = ["📋 <b>Список дилеров:</b>\n"]
    for d in dealers:
        role_icon = "👑" if d["role"] == "admin" else "👤"
        username = f"@{d['username']}" if d['username'] else "—"
        lines.append(f"{role_icon} <b>{d['full_name']}</b> ({username})\n   ID: <code>{d['user_id']}</code>")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=back_keyboard("back_dealers"),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "back_dealers")
async def back_dealers(callback: CallbackQuery):
    await callback.message.edit_text("👤 <b>Управление дилерами</b>", reply_markup=manage_dealers_keyboard(), parse_mode="HTML")


@router.callback_query(F.data == "add_admin")
async def add_admin_ask(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    await callback.message.edit_text(
        "➕ Введи <b>Telegram ID</b> пользователя которого хочешь сделать админом.\n\n"
        "ID можно узнать через @userinfobot",
        parse_mode="HTML",
        reply_markup=back_keyboard("back_dealers")
    )
    await state.set_state(AdminStates.waiting_dealer_id)


@router.message(AdminStates.waiting_dealer_id)
async def add_admin_save(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    try:
        user_id = int(message.text.strip())
    except Exception:
        await message.answer("❌ Неверный формат. Введи числовой ID")
        return

    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден. Он должен сначала написать боту /start")
        await state.clear()
        return

    await set_user_role(user_id, "admin")
    await state.clear()
    await message.answer(
        f"✅ <b>{user['full_name']}</b> теперь администратор",
        parse_mode="HTML",
        reply_markup=main_menu_admin()
    )


@router.callback_query(F.data == "del_dealer")
async def del_dealer_ask(callback: CallbackQuery, state: FSMContext):
    if not await is_admin(callback.from_user.id):
        return
    dealers = await get_all_dealers()
    lines = ["🗑 Введи ID дилера которого хочешь удалить:\n"]
    for d in dealers:
        role_icon = "👑" if d["role"] == "admin" else "👤"
        lines.append(f"{role_icon} {d['full_name']} — <code>{d['user_id']}</code>")

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=back_keyboard("back_dealers")
    )
    await state.set_state(AdminStates.waiting_delete_id)


@router.message(AdminStates.waiting_delete_id)
async def del_dealer_save(message: Message, state: FSMContext):
    if not await is_admin(message.from_user.id):
        return
    try:
        user_id = int(message.text.strip())
    except Exception:
        await message.answer("❌ Неверный формат ID")
        return

    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден")
        await state.clear()
        return

    await delete_user(user_id)
    await state.clear()
    await message.answer(
        f"✅ Дилер <b>{user['full_name']}</b> удалён из системы",
        parse_mode="HTML",
        reply_markup=main_menu_admin()
    )


# ───── НАВИГАЦИЯ ─────

@router.callback_query(F.data == "back_main")
async def back_main(callback: CallbackQuery):
    await callback.message.delete()


@router.callback_query(F.data == "settings")
async def back_settings(callback: CallbackQuery):
    hour = await get_setting("hour")
    minute = await get_setting("minute")
    enabled = await get_setting("enabled")
    status = "✅ включена" if enabled == "1" else "❌ выключена"
    await callback.message.edit_text(
        f"⚙️ <b>Настройки рассылки</b>\n\n"
        f"🕐 Время: <b>{hour}:{minute.zfill(2)}</b> UTC\n"
        f"Статус: <b>{status}</b>",
        reply_markup=settings_keyboard(),
        parse_mode="HTML"
    )
