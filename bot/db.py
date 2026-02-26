import aiosqlite
from datetime import datetime, timezone
from typing import Optional, Tuple


class Database:
    def __init__(self, path: str = "bot.db") -> None:
        self.path = path
        self.conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL;")
        await self.conn.execute("PRAGMA foreign_keys=ON;")

    async def close(self) -> None:
        if self.conn is not None:
            await self.conn.close()

    async def init(self) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")

        await self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS operators (
                user_id INTEGER PRIMARY KEY,
                name TEXT,
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discussion_chat_id INTEGER NOT NULL,
                comment_message_id INTEGER NOT NULL,
                operator_chat_message_id INTEGER NOT NULL,
                client_user_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                answered_at TEXT,
                deleted_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_messages_operator_msg
            ON messages (operator_chat_message_id);

            CREATE TABLE IF NOT EXISTS errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                context TEXT NOT NULL,
                error TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS metrics (
                key TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            );
            """
        )
        await self.conn.commit()

    async def is_operator(self, user_id: int) -> bool:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT 1 FROM operators WHERE user_id = ?", (user_id,)
        )
        row = await cur.fetchone()
        return row is not None

    async def add_operator(self, user_id: int, name: str) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        ts = _now()
        await self.conn.execute(
            "INSERT OR REPLACE INTO operators (user_id, name, added_at) VALUES (?, ?, ?)",
            (user_id, name, ts),
        )
        await self.conn.commit()

    async def remove_operator(self, user_id: int) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        await self.conn.execute("DELETE FROM operators WHERE user_id = ?", (user_id,))
        await self.conn.commit()

    async def add_message_mapping(
        self,
        discussion_chat_id: int,
        comment_message_id: int,
        operator_chat_message_id: int,
        client_user_id: int,
    ) -> int:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        ts = _now()
        cur = await self.conn.execute(
            """
            INSERT INTO messages
                (discussion_chat_id, comment_message_id, operator_chat_message_id, client_user_id, status, created_at)
            VALUES (?, ?, ?, ?, 'waiting', ?)
            """,
            (discussion_chat_id, comment_message_id, operator_chat_message_id, client_user_id, ts),
        )
        await self.conn.commit()
        return cur.lastrowid

    async def get_mapping_by_operator_message_id(
        self, operator_chat_message_id: int
    ) -> Optional[aiosqlite.Row]:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            """
            SELECT * FROM messages
            WHERE operator_chat_message_id = ?
            """,
            (operator_chat_message_id,),
        )
        row = await cur.fetchone()
        return row

    async def mark_answered(self, msg_id: int) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        ts = _now()
        await self.conn.execute(
            "UPDATE messages SET status = 'answered', answered_at = ? WHERE id = ?",
            (ts, msg_id),
        )
        await self.conn.commit()

    async def mark_deleted(self, msg_id: int) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        ts = _now()
        await self.conn.execute(
            "UPDATE messages SET status = 'deleted', deleted_at = ? WHERE id = ?",
            (ts, msg_id),
        )
        await self.conn.commit()

    async def count_waiting(self) -> int:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT COUNT(1) as c FROM messages WHERE status = 'waiting'"
        )
        row = await cur.fetchone()
        return int(row["c"]) if row else 0

    async def count_operators(self) -> int:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute("SELECT COUNT(1) as c FROM operators")
        row = await cur.fetchone()
        return int(row["c"]) if row else 0

    async def log_error(self, context: str, error: str) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        ts = _now()
        await self.conn.execute(
            "INSERT INTO errors (ts, context, error) VALUES (?, ?, ?)",
            (ts, context, error),
        )
        await self.conn.commit()

    async def last_error(self) -> Optional[Tuple[str, str]]:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT ts, error FROM errors ORDER BY id DESC LIMIT 1"
        )
        row = await cur.fetchone()
        if row is None:
            return None
        return row["ts"], row["error"]

    async def recent_errors(self, limit: int = 10) -> list[Tuple[str, str]]:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT ts, error FROM errors ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        rows = await cur.fetchall()
        return [(row["ts"], row["error"]) for row in rows]

    async def get_setting(self, key: str) -> Optional[str]:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        )
        row = await cur.fetchone()
        return row["value"] if row else None

    async def set_setting(self, key: str, value: str) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        await self.conn.execute(
            """
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        await self.conn.commit()

    async def increment_metric(self, key: str, delta: int = 1) -> None:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        await self.conn.execute(
            """
            INSERT INTO metrics (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = value + ?
            """,
            (key, delta, delta),
        )
        await self.conn.commit()

    async def get_metric(self, key: str) -> int:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            "SELECT value FROM metrics WHERE key = ?", (key,)
        )
        row = await cur.fetchone()
        return int(row["value"]) if row else 0

    async def avg_operator_response_sec(self) -> Optional[float]:
        if self.conn is None:
            raise RuntimeError("DB not connected")
        cur = await self.conn.execute(
            """
            SELECT AVG((julianday(answered_at) - julianday(created_at)) * 86400.0) as avg_sec
            FROM messages
            WHERE answered_at IS NOT NULL
            """
        )
        row = await cur.fetchone()
        if row is None or row["avg_sec"] is None:
            return None
        return float(row["avg_sec"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
