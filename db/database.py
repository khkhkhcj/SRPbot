import aiosqlite
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                full_name   TEXT,
                is_admin    INTEGER DEFAULT 0,
                created_at  TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS shifts (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                shift_date  TEXT,
                created_at  TEXT DEFAULT (datetime('now')),
                UNIQUE(user_id, shift_date),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );

            CREATE TABLE IF NOT EXISTS settings (
                key     TEXT PRIMARY KEY,
                value   TEXT
            );

            CREATE TABLE IF NOT EXISTS day_settings (
                shift_date  TEXT PRIMARY KEY,
                limit_count INTEGER,
                is_closed   INTEGER DEFAULT 0
            );

            -- Default settings
            INSERT OR IGNORE INTO settings (key, value) VALUES ('schedule_time', '09:00');
            INSERT OR IGNORE INTO settings (key, value) VALUES ('shift_limit', '5');
            INSERT OR IGNORE INTO settings (key, value) VALUES ('schedule_enabled', '1');
            INSERT OR IGNORE INTO settings (key, value) VALUES ('group_chat_id', '0');
        """)
        await db.commit()


# ── Users ──────────────────────────────────────────────

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            return await cur.fetchone()


async def upsert_user(user_id: int, username: str, full_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (user_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name
        """, (user_id, username, full_name))
        await db.commit()


async def set_admin(user_id: int, is_admin: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_admin=? WHERE user_id=?", (int(is_admin), user_id))
        await db.commit()


async def is_admin(user_id: int) -> bool:
    from config import ADMIN_IDS
    if user_id in ADMIN_IDS:
        return True
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT is_admin FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
            return bool(row and row[0])


async def get_all_users():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY full_name") as cur:
            return await cur.fetchall()


async def delete_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM users WHERE user_id=?", (user_id,))
        await db.commit()


# ── Settings ───────────────────────────────────────────

async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM settings WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
        await db.commit()


# ── Shifts ─────────────────────────────────────────────

async def get_shifts_for_date(shift_date: str):
    """Возвращает список пользователей записанных на дату"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.user_id, u.full_name, u.username
            FROM shifts s JOIN users u ON s.user_id = u.user_id
            WHERE s.shift_date = ?
            ORDER BY s.created_at
        """, (shift_date,)) as cur:
            return await cur.fetchall()


async def is_user_signed(user_id: int, shift_date: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM shifts WHERE user_id=? AND shift_date=?", (user_id, shift_date)
        ) as cur:
            return await cur.fetchone() is not None


async def sign_user(user_id: int, shift_date: str) -> bool:
    """Записать пользователя. Возвращает True если успешно, False если лимит"""
    limit = await get_day_limit(shift_date)
    current = await get_shifts_for_date(shift_date)
    already = await is_user_signed(user_id, shift_date)

    if already:
        return True
    if len(current) >= limit:
        return False

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO shifts (user_id, shift_date) VALUES (?,?)", (user_id, shift_date)
        )
        await db.commit()
    return True


async def unsign_user(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM shifts WHERE user_id=? AND shift_date=?", (user_id, shift_date))
        await db.commit()


async def get_user_shifts_month(user_id: int, year: int, month: int):
    async with aiosqlite.connect(DB_PATH) as db:
        pattern = f"{year}-{month:02d}-%"
        async with db.execute(
            "SELECT shift_date FROM shifts WHERE user_id=? AND shift_date LIKE ? ORDER BY shift_date",
            (user_id, pattern)
        ) as cur:
            return await cur.fetchall()


async def get_all_stats_month(year: int, month: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        pattern = f"{year}-{month:02d}-%"
        async with db.execute("""
            SELECT u.full_name, u.user_id, COUNT(s.id) as cnt
            FROM users u
            LEFT JOIN shifts s ON u.user_id = s.user_id AND s.shift_date LIKE ?
            GROUP BY u.user_id
            ORDER BY cnt DESC
        """, (pattern,)) as cur:
            return await cur.fetchall()


# ── Day settings ───────────────────────────────────────

async def get_day_limit(shift_date: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT limit_count FROM day_settings WHERE shift_date=?", (shift_date,)
        ) as cur:
            row = await cur.fetchone()
            if row and row[0]:
                return row[0]
    default = await get_setting("shift_limit")
    return int(default or 5)


async def get_day_closed(shift_date: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT is_closed FROM day_settings WHERE shift_date=?", (shift_date,)
        ) as cur:
            row = await cur.fetchone()
            return bool(row and row[0])


async def set_day_limit(shift_date: str, limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO day_settings (shift_date, limit_count)
            VALUES (?,?)
            ON CONFLICT(shift_date) DO UPDATE SET limit_count=excluded.limit_count
        """, (shift_date, limit))
        await db.commit()


async def set_day_closed(shift_date: str, closed: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO day_settings (shift_date, is_closed)
            VALUES (?,?)
            ON CONFLICT(shift_date) DO UPDATE SET is_closed=excluded.is_closed
        """, (shift_date, int(closed)))
        await db.commit()
