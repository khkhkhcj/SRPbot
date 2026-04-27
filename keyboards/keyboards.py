from datetime import date, timedelta
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from db.database import get_shifts_for_date, get_day_limit, get_day_closed, is_user_signed


def main_menu_kb(admin: bool = False) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="📅 Моё расписание"), KeyboardButton(text="👥 Кто работает сегодня")],
        [KeyboardButton(text="📊 Моя статистика")],
    ]
    if admin:
        buttons.append([KeyboardButton(text="📊 Статистика всех")])
        buttons.append([KeyboardButton(text="⚙️ Настройки рассылки"), KeyboardButton(text="📆 Управление днями")])
        buttons.append([KeyboardButton(text="👤 Управление дилерами")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def back_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]],
        resize_keyboard=True
    )


def schedule_settings_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🕐 Изменить время рассылки")],
            [KeyboardButton(text="🔁 Вкл/Выкл рассылку")],
            [KeyboardButton(text="◀️ Назад")],
        ],
        resize_keyboard=True
    )


def day_management_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔒 Закрыть запись на день"), KeyboardButton(text="🔓 Открыть запись на день")],
            [KeyboardButton(text="✏️ Изменить лимит на день")],
            [KeyboardButton(text="◀️ Назад")],
        ],
        resize_keyboard=True
    )


def dealer_management_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить дилера"), KeyboardButton(text="➖ Удалить дилера")],
            [KeyboardButton(text="📋 Список дилеров")],
            [KeyboardButton(text="◀️ Назад")],
        ],
        resize_keyboard=True
    )


async def week_schedule_kb(user_id: int) -> InlineKeyboardMarkup:
    """Инлайн-клавиатура с расписанием на 7 дней для группового чата"""
    today = date.today()
    buttons = []

    for i in range(7):
        day = today + timedelta(days=i)
        date_str = day.strftime("%Y-%m-%d")
        day_label = day.strftime("%a %d %b").capitalize()

        signed_users = await get_shifts_for_date(date_str)
        limit = await get_day_limit(date_str)
        is_closed = await get_day_closed(date_str)
        count = len(signed_users)
        is_signed = any(u["user_id"] == user_id for u in signed_users)

        if is_closed or count >= limit:
            status = "🔒"
            action = "closed"
        elif is_signed:
            status = "✅"
            action = f"unsign_{date_str}"
        else:
            status = "➕"
            action = f"sign_{date_str}"

        label = f"{status} {day_label} — {count}/{limit}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=action)])

    buttons.append([InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_schedule")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def days_picker_kb(action_prefix: str) -> InlineKeyboardMarkup:
    """Выбор дня (для админских действий — закрыть/открыть/лимит)"""
    today = date.today()
    buttons = []
    for i in range(7):
        day = today + timedelta(days=i)
        date_str = day.strftime("%Y-%m-%d")
        label = day.strftime("%a %d %b").capitalize()
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"{action_prefix}_{date_str}")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin_back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def users_list_kb(users, action_prefix: str) -> InlineKeyboardMarkup:
    """Список пользователей для удаления"""
    buttons = []
    for u in users:
        name = u["full_name"] or u["username"] or str(u["user_id"])
        buttons.append([InlineKeyboardButton(
            text=f"❌ {name}",
            callback_data=f"{action_prefix}_{u['user_id']}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin_back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
