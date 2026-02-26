from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.config import Config
from bot.db import Database

router = Router()


def _is_admin(message: Message, config: Config) -> bool:
    return message.from_user is not None and message.from_user.id == config.admin_user_id


@router.message(Command("status"))
async def status(message: Message, config: Config, db: Database) -> None:
    if not _is_admin(message, config):
        return

    waiting = await db.count_waiting()
    last_error = await db.last_error()
    operator_only = (await db.get_setting("operator_only")) == "1"
    total_comments = await db.get_metric("total_comments")
    llm_answered = await db.get_metric("llm_answered")
    operator_routed = await db.get_metric("operator_routed")
    operator_answered = await db.get_metric("operator_answered")
    avg_resp = await db.avg_operator_response_sec()
    last_error_text = (
        f"{last_error[0]} | {last_error[1]}" if last_error is not None else "none"
    )
    avg_text = f"{avg_resp:.1f}s" if avg_resp is not None else "n/a"

    text = (
        "Status:\n"
        f"Waiting: {waiting}\n"
        f"Operator-only: {operator_only}\n"
        f"Total comments: {total_comments}\n"
        f"LLM answered: {llm_answered}\n"
        f"Operator routed: {operator_routed}\n"
        f"Operator answered: {operator_answered}\n"
        f"Avg operator response: {avg_text}\n"
        f"Last error: {last_error_text}\n"
        f"LLM URL: {config.llm_url}"
    )
    await message.answer(text)


@router.message(Command("op_add"))
async def op_add(message: Message, config: Config, db: Database) -> None:
    if not _is_admin(message, config):
        return

    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Usage: /op_add <user_id> [name]")
        return

    user_id = int(parts[1])
    name = parts[2] if len(parts) > 2 else str(user_id)
    await db.add_operator(user_id, name)
    await message.answer(f"Operator added: {user_id}")


@router.message(Command("op_del"))
async def op_del(message: Message, config: Config, db: Database) -> None:
    if not _is_admin(message, config):
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Usage: /op_del <user_id>")
        return

    user_id = int(parts[1])
    await db.remove_operator(user_id)
    await message.answer(f"Operator removed: {user_id}")


@router.message(Command("id"))
async def chat_id(message: Message, config: Config) -> None:
    if not _is_admin(message, config):
        return
    await message.answer(f"chat_id: {message.chat.id}")


@router.message(Command("me"))
async def me(message: Message, config: Config) -> None:
    if not _is_admin(message, config):
        return
    if message.from_user is None:
        return
    await message.answer(f"user_id: {message.from_user.id}")


@router.message(Command("mode"))
async def mode(message: Message, config: Config, db: Database) -> None:
    if not _is_admin(message, config):
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        current = (await db.get_setting("operator_only")) == "1"
        await message.answer(f"Operator-only: {current}. Use /mode on|off")
        return

    value = parts[1].strip().lower()
    if value in ("on", "operator", "true", "1"):
        await db.set_setting("operator_only", "1")
        await message.answer("Operator-only mode: ON")
        return
    if value in ("off", "llm", "false", "0"):
        await db.set_setting("operator_only", "0")
        await message.answer("Operator-only mode: OFF")
        return

    await message.answer("Usage: /mode on|off")
