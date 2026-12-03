from datetime import datetime
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class ConsoleLoggerMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if isinstance(event, Message) and event.from_user:
            user = event.from_user
            username = f"@{user.username}" if user.username else user.full_name
            chat_info = "ЛС" if event.chat.type == "private" else f"Группа ({event.chat.title})"
            text = event.text or "<медиа/стикер>"
            print(f"[{now}] [{chat_info}] {username} (id={user.id}): {text}")

        elif isinstance(event, CallbackQuery) and event.from_user:
            user = event.from_user
            username = f"@{user.username}" if user.username else user.full_name
            print(f"[{now}] [Кнопка] {username} (id={user.id}) нажал: {event.data}")

        return await handler(event, data)
