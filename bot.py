"""
Точка входа Telegram-бота «Логопед Татьяна».

Запуск:
    python bot.py

Перед запуском необходимо создать файл .env (на основе .env.example)
и указать в нём BOT_TOKEN и ADMIN_ID.
"""

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent, Update
from aiohttp import web

from config import load_config
from database import Database
from handlers import main_router


def setup_logging() -> None:
    """Настраивает логирование в консоль и в файл bot.log."""
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(logging.Formatter(log_format))

    file_handler = logging.FileHandler("bot.log", encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(log_format))

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Снижаем уровень болтливости сторонних библиотек.
    logging.getLogger("aiogram").setLevel(logging.INFO)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)


async def run_healthcheck_server() -> None:
    """
    Поднимает крошечный HTTP-сервер, отвечающий 200 OK на GET /.

    Нужен ТОЛЬКО для бесплатного тарифа Render (Web Service), который
    требует, чтобы приложение слушало порт из переменной окружения PORT,
    и позволяет внешним сервисам (например, UptimeRobot) пинговать бота,
    чтобы Render не "усыплял" его из-за неактивности.

    Если вы разворачиваете бота как Background Worker (Render Starter+,
    Oracle Cloud VM, VPS и т.д.), эта функция не обязательна — можно
    просто не запускать её (см. main()).
    """
    port = int(os.getenv("PORT", "10000"))

    async def handle_root(request: web.Request) -> web.Response:
        return web.Response(text="Бот «Логопед Татьяна» работает ✅")

    app = web.Application()
    app.router.add_get("/", handle_root)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()

    logging.getLogger("bot").info("Health-check сервер запущен на порту %s", port)


async def on_error(event: ErrorEvent) -> None:
    """Глобальный обработчик ошибок, чтобы бот не падал при исключениях в хендлерах."""
    logger = logging.getLogger("bot.errors")
    logger.exception(
        "Ошибка при обработке апдейта %s: %s",
        event.update.update_id if isinstance(event.update, Update) else "unknown",
        event.exception,
    )


async def main() -> None:
    setup_logging()
    logger = logging.getLogger("bot")

    config = load_config()

    db = Database(config.database_path)
    await db.init()

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Пробрасываем зависимости (базу данных и конфиг) во все хендлеры через DI aiogram.
    dp["db"] = db
    dp["config"] = config

    dp.include_router(main_router)
    dp.errors.register(on_error)

    try:
        bot_info = await bot.get_me()
        logger.info("Бот запущен: @%s (id=%s)", bot_info.username, bot_info.id)
    except TelegramAPIError:
        logger.critical("Не удалось подключиться к Telegram API. Проверьте BOT_TOKEN.")
        sys.exit(1)

    await bot.delete_webhook(drop_pending_updates=True)

    # Если бот развёрнут на бесплатном Render Web Service, нужно слушать порт,
    # иначе Render сочтёт деплой неуспешным. Включается переменной окружения
    # RENDER_FREE_WEB_SERVICE=true (см. README -> "Бесплатный вариант на Render").
    use_healthcheck = os.getenv("RENDER_FREE_WEB_SERVICE", "false").lower() == "true"

    try:
        if use_healthcheck:
            await asyncio.gather(run_healthcheck_server(), dp.start_polling(bot))
        else:
            await dp.start_polling(bot)
    finally:
        await bot.session.close()
        logger.info("Бот остановлен.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger("bot").info("Бот выключен вручную.")
