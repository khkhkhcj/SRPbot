from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from datetime import date, timedelta
from database import user_has_shift, get_day_limit, get_shift_count, is_day_closed
from utils.helpers import format_date


def main_menu_dealer() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="📅 Моё расписание")
    kb.button(text="👥 Кто работает сегодня")
    kb.button(text="📊 Моя статистика")
    kb.adjust(1)
    return kb.as_markup(resize_keyboard=True)


def main_menu_admin() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="📅 Моё расписание")
    kb.button(text="👥 Кто работает сегодня")
    kb.button(text="📊 Статистика всех")
    kb.button(text="⚙️ Настройки рассылки")
    kb.button(text="📆 Управление днями")
    kb.button(text="👤 Управление дилерами")
    kb.adjust(1)
    return kb.as_markup(resize_keyboard=True)


def back_button() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="back_main")]
    ])


def broadcast_settings_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🕐 Изменить время рассылки", callback_data="set_broadcast_time")
    kb.button(text="🔁 Вкл/выкл рассылку", callback_data="toggle_broadcast")
    kb.button(text="◀️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()


def day_management_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔒 Закрыть запись на день", callback_data="close_day")
    kb.button(text="🔓 Открыть запись на день", callback_data="open_day")
    kb.button(text="✏️ Изменить лимит на день", callback_data="set_day_limit")
    kb.button(text="🔢 Изменить общий лимит", callback_data="set_global_limit")
    kb.button(text="◀️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()


def dealer_management_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➕ Добавить дилера", callback_data="add_dealer")
    kb.button(text="➖ Удалить дилера", callback_data="remove_dealer")
    kb.button(text="📋 Список дилеров", callback_data="list_dealers")
    kb.button(text="◀️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()


async def week_schedule_kb(tg_id: int) -> InlineKeyboardMarkup:
    """Inline keyboard with 7 days — toggles user's shift."""
    kb = InlineKeyboardBuilder()
    today = date.today()
    for i in range(7):
        d = today + timedelta(days=i)
        ds = d.isoformat()
        has = await user_has_shift(tg_id, ds)
        closed = await is_day_closed(ds)
        count = await get_shift_count(ds)
        limit = await get_day_limit(ds)
        full = count >= limit

        label = format_date(d)
        if has:
            btn_text = f"✅ {label}"
        elif closed or (full and not has):
            btn_text = f"🔒 {label} (нет мест)"
        else:
            btn_text = f"➕ {label} ({count}/{limit})"

        kb.button(text=btn_text, callback_data=f"shift:{ds}")
    kb.button(text="🔄 Обновить", callback_data="refresh_schedule")
    kb.adjust(1)
    return kb.as_markup()


async def broadcast_week_kb(tg_id: int) -> InlineKeyboardMarkup:
    """Same as week_schedule_kb but used in group chat broadcast."""
    return await week_schedule_kb(tg_id)


def days_select_kb(prefix: str) -> InlineKeyboardMarkup:
    """Select one of the next 7 days for admin actions."""
    kb = InlineKeyboardBuilder()
    today = date.today()
    for i in range(7):
        d = today + timedelta(days=i)
        label = format_date(d)
        kb.button(text=label, callback_data=f"{prefix}:{d.isoformat()}")
    kb.button(text="◀️ Назад", callback_data="back_main")
    kb.adjust(2)
    return kb.as_markup()


def users_list_kb(users, prefix: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for u in users:
        kb.button(text=u["name"], callback_data=f"{prefix}:{u['tg_id']}")
    kb.button(text="◀️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()
