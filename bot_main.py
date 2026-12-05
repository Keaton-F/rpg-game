import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

from bot.db import Database
from bot.group_pvp import group_router
from bot.handlers import router
from bot.middlewares import ConsoleLoggerMiddleware

load_dotenv()


def create_bot(token: str, proxy_url: str | None = None) -> Bot:
    """Создаёт экземпляр бота со стандартным подключением или через HTTP/SOCKS5 прокси."""
    if proxy_url:
        if proxy_url.startswith(("http://", "https://")) and "t.me/proxy" in proxy_url:
            logging.warning(
                "Ссылки MTProto (t.me/proxy) не поддерживаются Bot API. "
                "Используй формат socks5://host:port или http://host:port. Запуск напрямую."
            )
            return Bot(token=token)

        logging.info("Подключение к Telegram через прокси: %s", proxy_url.split("@")[-1])
        session = AiohttpSession(proxy=proxy_url)
        return Bot(token=token, session=session)

    logging.info("Подключение к Telegram напрямую (без прокси).")
    return Bot(token=token)


async def main() -> None:
    """Точка входа и запуск поллинга Telegram-бота."""
    logging.basicConfig(level=logging.INFO)

    bot_token = os.getenv("BOT_TOKEN")
    db_dsn = os.getenv("DB_DSN")
    if not bot_token or not db_dsn:
        raise RuntimeError("В файле .env не заданы BOT_TOKEN или DB_DSN.")

    proxy_url = os.getenv("PROXY_URL", "").strip() or None
    bot = create_bot(bot_token, proxy_url)

    dp = Dispatcher()
    dp.message.outer_middleware(ConsoleLoggerMiddleware())
    dp.callback_query.outer_middleware(ConsoleLoggerMiddleware())

    db = Database(db_dsn)
    await db.connect()

    dp["db"] = db
    dp.include_router(router)
    dp.include_router(group_router)

    try:
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
