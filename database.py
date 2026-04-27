import aiosqlite
from config import DB_PATH, DEFAULT_SHIFT_LIMIT, DEFAULT_SCHEDULE_TIME


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                tg_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                full_name TEXT,
                role TEXT DEFAULT 'dealer',  -- 'dealer' or 'admin'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                shift_date TEXT NOT NULL,  -- YYYY-MM-DD
                status TEXT DEFAULT 'active',  -- 'active' or 'cancelled'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, shift_date),
                FOREIGN KEY (user_id) REFERENCES users(tg_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS day_settings (
                shift_date TEXT PRIMARY KEY,
                limit_override INTEGER,
                is_closed INTEGER DEFAULT 0
            )
        """)
        # Дефолтные настройки
        await db.execute("""
            INSERT OR IGNORE INTO settings (key, value) VALUES
                ('schedule_time', ?),
                ('shift_limit', ?),
                ('schedule_enabled', '1'),
                ('last_poll_message_id', '0')
        """, (DEFAULT_SCHEDULE_TIME, str(DEFAULT_SHIFT_LIMIT)))
        await db.commit()


# ── Users ──────────────────────────────────────────────────────────────────

async def get_user(tg_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)) as cur:
            return await cur.fetchone()


async def upsert_user(tg_id: int, username: str, full_name: str, role: str = "dealer"):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (tg_id, username, full_name, role)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET username=excluded.username, full_name=excluded.full_name
        """, (tg_id, username, full_name, role))
        await db.commit()


async def set_user_role(tg_id: int, role: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET role = ? WHERE tg_id = ?", (role, tg_id))
        await db.commit()


async def get_all_users():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users ORDER BY full_name") as cur:
            return await cur.fetchall()


async def delete_user(tg_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM users WHERE tg_id = ?", (tg_id,))
        await db.execute("DELETE FROM shifts WHERE user_id = ?", (tg_id,))
        await db.commit()


# ── Settings ───────────────────────────────────────────────────────────────

async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM settings WHERE key = ?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else None


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        await db.commit()


# ── Day settings ───────────────────────────────────────────────────────────

async def get_day_settings(shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM day_settings WHERE shift_date = ?", (shift_date,)) as cur:
            return await cur.fetchone()


async def set_day_limit(shift_date: str, limit: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO day_settings (shift_date, limit_override)
            VALUES (?, ?)
            ON CONFLICT(shift_date) DO UPDATE SET limit_override=excluded.limit_override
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


async def get_effective_limit(shift_date: str) -> int:
    day = await get_day_settings(shift_date)
    if day and day["limit_override"]:
        return day["limit_override"]
    val = await get_setting("shift_limit")
    return int(val) if val else 5


# ── Shifts ─────────────────────────────────────────────────────────────────

async def get_shift(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM shifts WHERE user_id = ? AND shift_date = ? AND status = 'active'",
            (user_id, shift_date)
        ) as cur:
            return await cur.fetchone()


async def get_day_shifts(shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT s.*, u.full_name, u.username
            FROM shifts s
            JOIN users u ON s.user_id = u.tg_id
            WHERE s.shift_date = ? AND s.status = 'active'
            ORDER BY s.created_at
        """, (shift_date,)) as cur:
            return await cur.fetchall()


async def add_shift(user_id: int, shift_date: str) -> bool:
    """Returns True if added, False if already exists"""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                INSERT INTO shifts (user_id, shift_date, status)
                VALUES (?, ?, 'active')
                ON CONFLICT(user_id, shift_date) DO UPDATE SET status='active'
            """, (user_id, shift_date))
            await db.commit()
            return True
    except Exception:
        return False


async def cancel_shift(user_id: int, shift_date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE shifts SET status = 'cancelled'
            WHERE user_id = ? AND shift_date = ?
        """, (user_id, shift_date))
        await db.commit()


async def get_user_stats(user_id: int, month: str):
    """month format: YYYY-MM"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT COUNT(*) FROM shifts
            WHERE user_id = ? AND shift_date LIKE ? AND status = 'active'
        """, (user_id, f"{month}%")) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0


async def get_all_stats(month: str):
    """Returns stats for all users for given month"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.full_name, u.username, COUNT(s.id) as shift_count
            FROM users u
            LEFT JOIN shifts s ON u.tg_id = s.user_id
                AND s.shift_date LIKE ?
                AND s.status = 'active'
            GROUP BY u.tg_id
            ORDER BY shift_count DESC
        """, (f"{month}%",)) as cur:
            return await cur.fetchall()
