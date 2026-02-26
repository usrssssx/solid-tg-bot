from aiogram import Router
from aiogram.types import Message

from bot.config import Config
from bot.db import Database
from bot.llm_client import LLMClient, LLMResult
from bot.services.notifier import Notifier

router = Router()


@router.message()
async def handle_comment(
    message: Message,
    config: Config,
    db: Database,
    llm: LLMClient,
    notifier: Notifier,
) -> None:
    if message.chat.id != config.discussion_chat_id:
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    if await db.is_operator(message.from_user.id):
        return

    text = message.text or message.caption or ""
    await db.increment_metric("total_comments")

    operator_only = (await db.get_setting("operator_only")) == "1"

    result: LLMResult
    if operator_only or not text.strip():
        result = LLMResult(verdict="operator", text=None, raw="")
    else:
        try:
            result = await llm.classify(text)
        except Exception as exc:
            await notifier.error("llm", exc)
            result = LLMResult(verdict="operator", text=None, raw="")

    if result.verdict == "answer":
        try:
            await message.answer(result.text, reply_to_message_id=message.message_id)
            await db.increment_metric("llm_answered")
        except Exception as exc:
            await notifier.error("answer_send", exc)
        return

    try:
        await db.increment_metric("operator_routed")
        copied = await message.bot.copy_message(
            chat_id=config.operator_chat_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )
        await db.add_message_mapping(
            discussion_chat_id=message.chat.id,
            comment_message_id=message.message_id,
            operator_chat_message_id=copied.message_id,
            client_user_id=message.from_user.id,
        )

    except Exception as exc:
        await notifier.error("operator_forward", exc)
