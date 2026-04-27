import aiosqlite
from datetime import date

DB_PATH = "dealer_bot.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                full_name   TEXT,
                role        TEXT DEFAULT 'dealer',  -- 'admin' или 'dealer'
                created_at  TEXT DEFAULT (date('now'))
            );

            CREATE TABLE IF NOT EXISTS shifts (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                shift_date  TEXT,   -- формат YYYY-MM-DD
                status      TEXT DEFAULT 'active',  -- 'active' или 'cancelled'
                created_at  TEXT DEFAULT (datetime('now')),
                UNIQUE(user_id, shift_date),
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            );

            CREATE TABLE IF NOT EXISTS day_settings (
                shift_date  TEXT PRIMARY KEY,
                limit_seats INTEGER DEFAULT 5,
                is_closed   INTEGER DEFAULT 0   -- 0=открыто, 1=закрыто вручную
            );

            CREATE TABLE IF NOT EXISTS bot_settings (
                key   TEXT PRIMARY KEY,
                value TEXT
            );
        """)

        # Настройки по умолчанию
        await db.execute("""
            INSERT OR IGNORE INTO bot_settings (key, value) VALUES
            ('hour', '8'),
            ('minute', '0'),
            ('default_limit', '5'),
            ('enabled', '1')
        """)
        await db.commit()


# ───── ПОЛЬЗОВАТЕЛИ ─────

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            return await cur.fetchone()


async def upsert_user(user_id: int, username: str, full_name: str, role: str = "dealer"):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (user_id, username, full_name, role)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name
        """, (user_id, username, full_name, role))
        await db.commit()


async def set_user_role(user_id: int, role: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET role=? WHERE user_id=?", (role, user_id))
        await db.commit()


async def get_all_dealers():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY full_name") as cur:
            return await cur.fetchall()


async def delete_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM users WHERE user_id=?", (user_id,))
        await db.commit()


# ───── СМЕНЫ ─────

async def get_shift(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM shifts WHERE user_id=? AND shift_date=? AND status='active'",
            (user_id, shift_date)
        ) as cur:
            return await cur.fetchone()


async def add_shift(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO shifts (user_id, shift_date, status)
            VALUES (?, ?, 'active')
            ON CONFLICT(user_id, shift_date) DO UPDATE SET status='active'
        """, (user_id, shift_date))
        await db.commit()


async def cancel_shift(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE shifts SET status='cancelled'
            WHERE user_id=? AND shift_date=?
        """, (user_id, shift_date))
        await db.commit()


async def get_shifts_for_date(shift_date: str):
    """Все активные записи на конкретный день"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT s.*, u.full_name, u.username
            FROM shifts s JOIN users u ON s.user_id=u.user_id
            WHERE s.shift_date=? AND s.status='active'
            ORDER BY s.created_at
        """, (shift_date,)) as cur:
            return await cur.fetchall()


async def get_user_shifts(user_id: int, month: str):
    """Смены пользователя за месяц (month = 'YYYY-MM')"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM shifts
            WHERE user_id=? AND shift_date LIKE ? AND status='active'
            ORDER BY shift_date
        """, (user_id, f"{month}%")) as cur:
            return await cur.fetchall()


async def get_monthly_stats(month: str):
    """Статистика всех дилеров за месяц"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.full_name, u.username, COUNT(s.id) as shift_count
            FROM users u
            LEFT JOIN shifts s ON u.user_id=s.user_id
                AND s.shift_date LIKE ? AND s.status='active'
            GROUP BY u.user_id
            ORDER BY shift_count DESC
        """, (f"{month}%",)) as cur:
            return await cur.fetchall()


# ───── НАСТРОЙКИ ДНЯ ─────

async def get_day_settings(shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM day_settings WHERE shift_date=?", (shift_date,)) as cur:
            row = await cur.fetchone()
        if not row:
            # Создаём с дефолтными настройками
            default_limit = await get_setting("default_limit")
            await db.execute("""
                INSERT OR IGNORE INTO day_settings (shift_date, limit_seats, is_closed)
                VALUES (?, ?, 0)
            """, (shift_date, int(default_limit)))
            await db.commit()
            async with db.execute("SELECT * FROM day_settings WHERE shift_date=?", (shift_date,)) as cur:
                row = await cur.fetchone()
        return row


async def set_day_limit(shift_date: str, limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO day_settings (shift_date, limit_seats)
            VALUES (?, ?)
            ON CONFLICT(shift_date) DO UPDATE SET limit_seats=excluded.limit_seats
        """, (shift_date, limit))
        await db.commit()


async def set_day_closed(shift_date: str, is_closed: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO day_settings (shift_date, is_closed)
            VALUES (?, ?)
            ON CONFLICT(shift_date) DO UPDATE SET is_closed=excluded.is_closed
        """, (shift_date, 1 if is_closed else 0))
        await db.commit()


# ───── НАСТРОЙКИ БОТА ─────

async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM bot_settings WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO bot_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, value))
        await db.commit()
