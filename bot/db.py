import json
from typing import Any

import asyncpg

from src.characters import CHARACTER_CLASSES, Character
from src.factories import create_item_from_data


class Database:
    """Асинхронный слой доступа к данным игроков в PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        """Инициализирует объект подключения с указанной строкой DSN."""
        self.dsn = dsn
        self.pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        """Создаёт пул соединений с БД и при необходимости инициализирует таблицу players."""
        self.pool = await asyncpg.create_pool(self.dsn)
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS players (
                    telegram_id BIGINT PRIMARY KEY,
                    username TEXT,
                    character_data JSONB NOT NULL
                )
                """
            )
            await conn.execute(
                """
                ALTER TABLE players ADD COLUMN IF NOT EXISTS username TEXT
                """
            )

    async def close(self) -> None:
        """Корректно закрывает пул соединений с базой данных."""
        if self.pool:
            await self.pool.close()

    def _serialize_character(self, character: Character) -> str:
        """Преобразует объект персонажа и его инвентарь в JSON-строку для сохранения."""
        data: dict[str, Any] = character.__dict__.copy()

        if character.hands is None:
            data["hands"] = None
        else:
            data["hands"] = {
                "id": character.hands.item_id,
                "durability": character.hands.durability,
            }

        data["inventory"] = {
            "slots": [
                None if item is None else {"id": item.item_id, "durability": item.durability}
                for item in character.inventory.slots
            ],
            "currency": character.inventory.currency,
        }
        data["type"] = character.__class__.__name__
        return json.dumps(data, ensure_ascii=False)

    def _deserialize_character(self, raw_data: str | dict[str, Any]) -> Character:
        """Восстанавливает объект персонажа со всеми предметами из словаря или JSON-строки."""
        data: dict[str, Any] = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
        character_class = CHARACTER_CLASSES[data["type"]]
        character: Character = character_class.from_dict(data)
        character.hands = create_item_from_data(data["hands"])
        character.inventory.slots = [
            create_item_from_data(item_data) for item_data in data["inventory"]["slots"]
        ]
        return character

    async def save_player(self, telegram_id: int, character: Character, username: str | None = None) -> None:
        """Создаёт или обновляет запись персонажа игрока в базе данных."""
        if not self.pool:
            raise RuntimeError("Пул соединений с базой данных не инициализирован.")

        json_str = self._serialize_character(character)
        clean_username = username.lower() if username else None

        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO players (telegram_id, username, character_data)
                VALUES ($1, $2, $3::jsonb)
                ON CONFLICT (telegram_id)
                DO UPDATE SET
                    character_data = EXCLUDED.character_data,
                    username = COALESCE(EXCLUDED.username, players.username)
                """,
                telegram_id,
                clean_username,
                json_str,
            )

    async def update_username(self, telegram_id: int, username: str | None) -> None:
        """Обновляет актуальный @username игрока, если он изменился в Telegram."""
        if not username or not self.pool:
            return

        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE players SET username = $1 WHERE telegram_id = $2",
                username.lower(),
                telegram_id,
            )

    async def load_player(self, telegram_id: int) -> Character | None:
        """Загружает персонажа из БД по его Telegram ID. Возвращает None, если герой не создан."""
        if not self.pool:
            return None

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT character_data FROM players WHERE telegram_id = $1",
                telegram_id,
            )
            if not row:
                return None
            return self._deserialize_character(row["character_data"])

    async def load_player_by_username(self, username: str) -> tuple[int | None, Character | None]:
        """Ищет игрока в БД по @username и возвращает кортеж (telegram_id, Character)."""
        if not self.pool:
            return None, None

        clean_username = username.lstrip("@").lower()
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT telegram_id, character_data FROM players WHERE username = $1",
                clean_username,
            )
            if not row:
                return None, None
            return int(row["telegram_id"]), self._deserialize_character(row["character_data"])

    async def get_all_player_ids(self) -> list[int]:
        """Возвращает список Telegram ID всех зарегистрированных игроков."""
        if not self.pool:
            return []

        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT telegram_id FROM players")
            return [int(row["telegram_id"]) for row in rows]

    async def delete_player(self, telegram_id: int) -> bool:
        """Удаляет персонажа игрока из базы данных. Возвращает True при успешном удалении."""
        if not self.pool:
            return False

        async with self.pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM players WHERE telegram_id = $1",
                telegram_id,
            )
            return result == "DELETE 1"
