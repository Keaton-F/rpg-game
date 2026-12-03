import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from dotenv import load_dotenv

from bot.db import Database
from bot.group_pvp import group_router
from bot.handlers import router
from bot.middlewares import ConsoleLoggerMiddleware

load_dotenv()


async def main():
    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=os.getenv("BOT_TOKEN"))
    dp = Dispatcher()
    dp.message.outer_middleware(ConsoleLoggerMiddleware())
    dp.callback_query.outer_middleware(ConsoleLoggerMiddleware())

    db = Database(os.getenv("DB_DSN"))
    await db.connect()

    dp["db"] = db
    dp.include_router(router)
    dp.include_router(group_router)

    try:
        await dp.start_polling(bot)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
