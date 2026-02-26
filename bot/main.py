import asyncio
import logging
from logging.handlers import RotatingFileHandler
import signal

from aiogram import Bot, Dispatcher

from bot.config import from_env
from bot.db import Database
from bot.handlers import admin, comments, operators
from bot.llm_client import LLMClient
from bot.services.admin_server import AdminServer
from bot.services.notifier import Notifier
from bot.services.scheduler import Scheduler


async def main() -> None:
    config = from_env()
    if not config.bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    _setup_logging(config)

    bot = Bot(token=config.bot_token)
    dp = Dispatcher()

    db = Database()
    await db.connect()
    await db.init()
    if await db.get_setting("operator_only") is None:
        await db.set_setting(
            "operator_only", "1" if config.operator_only_default else "0"
        )

    llm = LLMClient(config.llm_url, config.llm_model, config.llm_timeout_sec)
    notifier = Notifier(bot, db, config.admin_user_id)
    scheduler = Scheduler(bot, db, notifier, config.delete_delay_sec)
    admin_server = AdminServer(config, db)

    dp["config"] = config
    dp["db"] = db
    dp["llm"] = llm
    dp["notifier"] = notifier
    dp["scheduler"] = scheduler

    dp.include_router(admin.router)
    dp.include_router(comments.router)
    dp.include_router(operators.router)

    loop = asyncio.get_running_loop()

    def _loop_exception_handler(loop, context):  # type: ignore[no-untyped-def]
        exc = context.get("exception") or RuntimeError(context.get("message", "loop error"))
        loop.create_task(notifier.error("loop_exception", exc))

    loop.set_exception_handler(_loop_exception_handler)

    async def _notify_start() -> None:
        try:
            await bot.send_message(config.admin_user_id, "Bot started.")
        except Exception:
            pass

    async def _notify_stop(reason: str) -> None:
        try:
            await bot.send_message(config.admin_user_id, f"Bot stopped: {reason}")
        except Exception:
            pass

    def _handle_signal(signame: str) -> None:
        loop.create_task(_notify_stop(signame))

    for signame in ("SIGINT", "SIGTERM"):
        if hasattr(signal, signame):
            loop.add_signal_handler(getattr(signal, signame), _handle_signal, signame)

    try:
        await admin_server.start()
        await _notify_start()
        try:
            await dp.start_polling(bot)
        except Exception as exc:
            await notifier.error("bot_crash", exc)
            raise
    finally:
        await admin_server.stop()
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())


def _setup_logging(config) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if config.log_file:
        handlers.append(
            RotatingFileHandler(
                config.log_file,
                maxBytes=config.log_max_bytes,
                backupCount=config.log_backup_count,
                encoding="utf-8",
            )
        )
    logging.basicConfig(
        level=logging.INFO,
        handlers=handlers,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
