import json
import asyncpg

from src.characters import CHARACTER_CLASSES
from src.factories import create_item_from_data


class Database:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.pool = None

    async def connect(self):
        self.pool = await asyncpg.create_pool(self.dsn)
        async with self.pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS players (
                    telegram_id BIGINT PRIMARY KEY,
                    username TEXT,
                    character_data JSONB NOT NULL
                )
            """)
            # Если таблица была создана раньше без колонки username — аккуратно добавим её
            await conn.execute("""
                ALTER TABLE players ADD COLUMN IF NOT EXISTS username TEXT
            """)

    async def close(self):
        if self.pool:
            await self.pool.close()

    def _serialize_character(self, character) -> str:
        data = character.__dict__.copy()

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

    def _deserialize_character(self, raw_data):
        data = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
        character_class = CHARACTER_CLASSES[data["type"]]
        character = character_class.from_dict(data)
        character.hands = create_item_from_data(data["hands"])
        character.inventory.slots = [
            create_item_from_data(item_data) for item_data in data["inventory"]["slots"]
        ]
        return character

    async def save_player(self, telegram_id: int, character, username: str | None = None):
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

    async def update_username(self, telegram_id: int, username: str | None):
        if not username:
            return
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE players SET username = $1 WHERE telegram_id = $2",
                username.lower(),
                telegram_id,
            )

    async def load_player(self, telegram_id: int):
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT character_data FROM players WHERE telegram_id = $1",
                telegram_id,
            )
            if not row:
                return None
            return self._deserialize_character(row["character_data"])

    async def load_player_by_username(self, username: str):
        clean_username = username.lstrip("@").lower()
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT telegram_id, character_data FROM players WHERE username = $1",
                clean_username,
            )
            if not row:
                return None, None
            return row["telegram_id"], self._deserialize_character(row["character_data"])

    async def get_all_player_ids(self) -> list[int]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT telegram_id FROM players")
            return [row["telegram_id"] for row in rows]

    async def delete_player(self, telegram_id: int) -> bool:
        async with self.pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM players WHERE telegram_id = $1",
                telegram_id,
            )
            return result == "DELETE 1"
