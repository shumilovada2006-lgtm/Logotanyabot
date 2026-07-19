"""
Работа с базой данных SQLite.

Хранит заявки на запись (записи из FSM-анкеты), чтобы у Татьяны
всегда был архив обращений даже без доступа к переписке в Telegram.
"""

import logging
from datetime import datetime

import aiosqlite

logger = logging.getLogger(__name__)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT,
    name TEXT NOT NULL,
    age TEXT NOT NULL,
    phone TEXT NOT NULL,
    problem TEXT NOT NULL,
    day TEXT NOT NULL,
    time TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Database:
    """Простая обёртка над aiosqlite для хранения заявок на запись."""

    def __init__(self, path: str):
        self.path = path

    async def init(self) -> None:
        """Создаёт таблицу, если она ещё не существует."""
        async with aiosqlite.connect(self.path) as db:
            await db.execute(CREATE_TABLE_SQL)
            await db.commit()
        logger.info("База данных инициализирована: %s", self.path)

    async def add_booking(
        self,
        user_id: int,
        username: str | None,
        name: str,
        age: str,
        phone: str,
        problem: str,
        day: str,
        time: str,
    ) -> int:
        """Сохраняет новую заявку в базу данных и возвращает её id."""
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                INSERT INTO bookings
                    (user_id, username, name, age, phone, problem, day, time, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, username, name, age, phone, problem, day, time, created_at),
            )
            await db.commit()
            booking_id = cursor.lastrowid
        logger.info("Новая заявка #%s сохранена в базу (user_id=%s)", booking_id, user_id)
        return booking_id

    async def get_all_bookings(self) -> list[tuple]:
        """Возвращает все заявки (используется для отладки/выгрузки)."""
        async with aiosqlite.connect(self.path) as db:
            async with db.execute(
                "SELECT * FROM bookings ORDER BY id DESC"
            ) as cursor:
                rows = await cursor.fetchall()
        return rows
