from datetime import date

DAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = ["", "янв", "фев", "мар", "апр", "май", "июн",
             "июл", "авг", "сен", "окт", "ноя", "дек"]
MONTHS_FULL_RU = ["", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                  "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]


def format_date(d: date) -> str:
    return f"{DAYS_RU[d.weekday()]} {d.day} {MONTHS_RU[d.month]}"


def format_date_full(d: date) -> str:
    return f"{d.day} {MONTHS_RU[d.month]} ({DAYS_RU[d.weekday()]})"


def build_week_text(week: list) -> str:
    lines = ["📅 <b>Расписание на 7 дней:</b>\n"]
    for day in week:
        d = day["date"]
        label = format_date(d)
        count = day["count"]
        limit = day["limit"]
        closed = day["closed"]
        if closed:
            status = "🔒 закрыто"
        elif count >= limit:
            status = f"✅ {count}/{limit} мест нет"
        else:
            status = f"🟢 {count}/{limit}"
        workers = day["workers"]
        names = ", ".join(w["name"] for w in workers) if workers else "—"
        lines.append(f"<b>{label}</b> — {status}\n  👥 {names}")
    return "\n".join(lines)


def build_today_text(day: dict) -> str:
    d = day["date"]
    label = format_date_full(d)
    count = day["count"]
    limit = day["limit"]
    closed = day["closed"]
    workers = day["workers"]
    if closed:
        status = "🔒 Запись закрыта"
    elif count >= limit:
        status = f"✅ Мест нет ({count}/{limit})"
    else:
        status = f"🟢 Мест свободно: {limit - count} из {limit}"
    names = "\n".join(f"  • {w['name']}" for w in workers) if workers else "  (никого)"
    return f"📅 <b>{label}</b>\n{status}\n\n<b>Работают сегодня:</b>\n{names}"
