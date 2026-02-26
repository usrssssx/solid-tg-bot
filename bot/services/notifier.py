from aiogram import Bot

from bot.db import Database


class Notifier:
    def __init__(self, bot: Bot, db: Database, admin_user_id: int) -> None:
        self.bot = bot
        self.db = db
        self.admin_user_id = admin_user_id

    async def error(self, context: str, exc: Exception) -> None:
        msg = f"[{context}] {type(exc).__name__}: {exc}"
        await self.db.log_error(context, msg)
        try:
            await self.bot.send_message(self.admin_user_id, msg)
        except Exception:
            # Avoid recursion if Telegram is down
            pass
