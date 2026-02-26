from aiogram import Router
from aiogram.types import Message

from bot.config import Config
from bot.db import Database
from bot.services.notifier import Notifier
from bot.services.scheduler import Scheduler

router = Router()


@router.message()
async def handle_operator_reply(
    message: Message,
    config: Config,
    db: Database,
    scheduler: Scheduler,
    notifier: Notifier,
) -> None:
    if message.chat.id != config.operator_chat_id:
        return
    if message.reply_to_message is None:
        return

    reply_text = message.text or message.caption or ""
    if not reply_text.strip():
        return

    try:
        mapping = await db.get_mapping_by_operator_message_id(
            message.reply_to_message.message_id
        )
        if mapping is None:
            return

        await message.bot.send_message(
            chat_id=mapping["discussion_chat_id"],
            text=reply_text,
            reply_to_message_id=mapping["comment_message_id"],
        )
        await db.mark_answered(mapping["id"])
        await db.increment_metric("operator_answered")
        scheduler.schedule_delete(
            mapping["discussion_chat_id"], mapping["comment_message_id"], mapping["id"]
        )
    except Exception as exc:
        await notifier.error("operator_reply", exc)
