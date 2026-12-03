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
                    character_data JSONB NOT NULL
                )
            """)

    async def close(self):
        if self.pool:
            await self.pool.close()

    async def save_player(self, telegram_id: int, character):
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

        json_str = json.dumps(data, ensure_ascii=False)
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO players (telegram_id, character_data)
                VALUES ($1, $2::jsonb)
                ON CONFLICT (telegram_id)
                DO UPDATE SET character_data = EXCLUDED.character_data
                """,
                telegram_id,
                json_str,
            )

    async def load_player(self, telegram_id: int):
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT character_data FROM players WHERE telegram_id = $1",
                telegram_id,
            )
            if not row:
                return None

            data = json.loads(row["character_data"]) if isinstance(row["character_data"], str) else row["character_data"]

            character_class = CHARACTER_CLASSES[data["type"]]
            character = character_class.from_dict(data)
            character.hands = create_item_from_data(data["hands"])
            character.inventory.slots = [
                create_item_from_data(item_data) for item_data in data["inventory"]["slots"]
            ]
            return character
