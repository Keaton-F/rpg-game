import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from dotenv import load_dotenv

from bot.db import Database
from bot.handlers import router

load_dotenv()


async def main():
    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=os.getenv("BOT_TOKEN"))
    dp = Dispatcher()

    db = Database(os.getenv("DB_DSN"))
    await db.connect()

    # Прокидываем объект db во все хендлеры автоматически
    dp["db"] = db
    dp.include_router(router)

    try:
        await dp.start_polling(bot)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
