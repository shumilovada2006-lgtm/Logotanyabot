"""
Конфигурация проекта.

Все настройки берутся из переменных окружения (.env файл).
Используется для того, чтобы не хранить токены и id администратора в коде.
"""

import os
import sys
import logging
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class Config:
    bot_token: str
    admin_id: int
    database_path: str


def load_config() -> Config:
    """Загружает и валидирует конфигурацию из переменных окружения."""

    bot_token = os.getenv("BOT_TOKEN")
    admin_id_raw = os.getenv("ADMIN_ID")
    database_path = os.getenv("DATABASE_PATH", "bookings.db")

    if not bot_token:
        logger.critical(
            "Переменная окружения BOT_TOKEN не задана. "
            "Скопируйте .env.example в .env и укажите токен бота."
        )
        sys.exit(1)

    if not admin_id_raw:
        logger.critical(
            "Переменная окружения ADMIN_ID не задана. "
            "Укажите Telegram ID администратора в .env файле."
        )
        sys.exit(1)

    try:
        admin_id = int(admin_id_raw)
    except ValueError:
        logger.critical("ADMIN_ID должен быть числом (Telegram user id).")
        sys.exit(1)

    return Config(bot_token=bot_token, admin_id=admin_id, database_path=database_path)
