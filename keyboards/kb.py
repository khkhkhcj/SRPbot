from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from datetime import date, timedelta
from database.db import get_shifts_for_date, get_day_settings
import locale

DAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = ["янв", "фев", "мар", "апр", "май", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]


def format_date_ru(d: date) -> str:
    return f"{DAYS_RU[d.weekday()]} {d.day} {MONTHS_RU[d.month - 1]}"


# ───── ГЛАВНОЕ МЕНЮ ─────

def main_menu_dealer() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="📅 Моё расписание")],
        [KeyboardButton(text="👥 Кто работает сегодня")],
        [KeyboardButton(text="📊 Моя статистика")],
    ], resize_keyboard=True)


def main_menu_admin() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="📅 Моё расписание")],
        [KeyboardButton(text="👥 Кто работает сегодня")],
        [KeyboardButton(text="📊 Статистика всех")],
        [KeyboardButton(text="⚙️ Настройки рассылки")],
        [KeyboardButton(text="📆 Управление днями")],
        [KeyboardButton(text="👤 Управление дилерами")],
    ], resize_keyboard=True)


# ───── РАСПИСАНИЕ НА 7 ДНЕЙ (групповой чат) ─────

async def week_schedule_keyboard(viewer_id: int = None) -> tuple[str, InlineKeyboardMarkup]:
    """Возвращает текст + клавиатуру для опроса на неделю"""
    today = date.today()
    buttons = []
    text_lines = ["📋 <b>Запись на смены — выбери дни когда работаешь:</b>\n"]

    for i in range(0, 7):  # сегодня + 6 дней
        d = today + timedelta(days=i)
        date_str = d.isoformat()
        day_label = format_date_ru(d)

        shifts = await get_shifts_for_date(date_str)
        day_cfg = await get_day_settings(date_str)
        limit = day_cfg["limit_seats"]
        is_closed = bool(day_cfg["is_closed"])
        count = len(shifts)

        # Проверяем записан ли текущий пользователь
        user_signed = viewer_id and any(s["user_id"] == viewer_id for s in shifts)

        if is_closed or count >= limit:
            status = "🔒 закрыто"
            btn_row = [InlineKeyboardButton(
                text=f"🔒 {day_label} — нет мест",
                callback_data=f"full_{date_str}"
            )]
        else:
            status = f"{count}/{limit} мест"
            if user_signed:
                btn_row = [InlineKeyboardButton(
                    text=f"✅ {day_label} ({count}/{limit}) — Отменить",
                    callback_data=f"unshift_{date_str}"
                )]
            else:
                btn_row = [InlineKeyboardButton(
                    text=f"📌 {day_label} — {count}/{limit} — Записаться",
                    callback_data=f"shift_{date_str}"
                )]

        text_lines.append(f"<b>{day_label}</b> — {status}")
        buttons.append(btn_row)

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    return "\n".join(text_lines), keyboard


# ───── МОЁ РАСПИСАНИЕ (личка) ─────

async def my_schedule_keyboard(user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    today = date.today()
    buttons = []
    text_lines = ["📅 <b>Твоё расписание на 7 дней:</b>\n"]

    for i in range(0, 7):
        d = today + timedelta(days=i)
        date_str = d.isoformat()
        day_label = format_date_ru(d)

        shifts = await get_shifts_for_date(date_str)
        day_cfg = await get_day_settings(date_str)
        limit = day_cfg["limit_seats"]
        is_closed = bool(day_cfg["is_closed"])
        count = len(shifts)
        user_signed = any(s["user_id"] == user_id for s in shifts)

        if user_signed:
            text_lines.append(f"✅ <b>{day_label}</b> — ты записан")
            buttons.append([InlineKeyboardButton(
                text=f"❌ Отменить {day_label}",
                callback_data=f"unshift_{date_str}"
            )])
        elif is_closed or count >= limit:
            text_lines.append(f"🔒 <b>{day_label}</b> — мест нет ({count}/{limit})")
        else:
            text_lines.append(f"⬜ <b>{day_label}</b> — {count}/{limit} мест")
            buttons.append([InlineKeyboardButton(
                text=f"➕ Записаться {day_label}",
                callback_data=f"shift_{date_str}"
            )])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    return "\n".join(text_lines), keyboard


# ───── НАСТРОЙКИ РАССЫЛКИ (админ) ─────

def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🕐 Изменить время рассылки", callback_data="set_time")],
        [InlineKeyboardButton(text="🔁 Включить / Выключить рассылку", callback_data="toggle_enabled")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


# ───── УПРАВЛЕНИЕ ДНЯМИ (админ) ─────

def manage_days_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔒 Закрыть запись на день", callback_data="close_day")],
        [InlineKeyboardButton(text="🔓 Открыть запись на день", callback_data="open_day")],
        [InlineKeyboardButton(text="✏️ Изменить лимит мест на день", callback_data="set_limit")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


# ───── ВЫБОР ДНЯ (для управления) ─────

def pick_day_keyboard(action: str) -> InlineKeyboardMarkup:
    today = date.today()
    buttons = []
    for i in range(1, 8):
        d = today + timedelta(days=i)
        label = format_date_ru(d)
        buttons.append([InlineKeyboardButton(
            text=label,
            callback_data=f"{action}_{d.isoformat()}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="manage_days")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ───── УПРАВЛЕНИЕ ДИЛЕРАМИ (админ) ─────

def manage_dealers_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить дилера (сделать админом)", callback_data="add_admin")],
        [InlineKeyboardButton(text="➖ Удалить дилера", callback_data="del_dealer")],
        [InlineKeyboardButton(text="📋 Список дилеров", callback_data="list_dealers")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")],
    ])


def back_keyboard(callback: str = "back_main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data=callback)]
    ])
