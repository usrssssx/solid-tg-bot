import asyncio
from typing import Set

from aiogram import Bot

from bot.db import Database
from bot.services.notifier import Notifier


class Scheduler:
    def __init__(
        self,
        bot: Bot,
        db: Database,
        notifier: Notifier,
        delete_delay_sec: int,
    ) -> None:
        self.bot = bot
        self.db = db
        self.notifier = notifier
        self.delete_delay_sec = delete_delay_sec
        self._tasks: Set[asyncio.Task] = set()

    def schedule_delete(self, discussion_chat_id: int, message_id: int, mapping_id: int) -> None:
        task = asyncio.create_task(
            self._delete_after_delay(discussion_chat_id, message_id, mapping_id)
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _delete_after_delay(
        self, discussion_chat_id: int, message_id: int, mapping_id: int
    ) -> None:
        await asyncio.sleep(self.delete_delay_sec)
        try:
            await self.bot.delete_message(discussion_chat_id, message_id)
            await self.db.mark_deleted(mapping_id)
        except Exception as exc:
            await self.notifier.error("delete_message", exc)
