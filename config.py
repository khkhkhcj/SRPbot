from dotenv import load_dotenv
load_dotenv()

import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# Вставь сюда токен своего бота от @BotFather
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# ID группового чата (получить можно добавив бота в чат и написав /start)
GROUP_CHAT_ID = int(os.getenv("GROUP_CHAT_ID", "0"))

# ID главного дилера (твой Telegram user_id)
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "0").split(",") if x]

# Время рассылки по умолчанию (час, минута) — UTC+0, пересчитай под свой часовой пояс
DEFAULT_HOUR = 8
DEFAULT_MINUTE = 0

# Лимит мест по умолчанию
DEFAULT_LIMIT = 5

# На сколько дней вперёд открыта запись
DAYS_AHEAD = 7
