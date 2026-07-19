import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from osa.bot import texts


class ThrottleMiddleware(BaseMiddleware):
    """Простий антифлуд: не частіше одного повідомлення на rate секунд.

    Кнопки (callback query) не обмежуються, щоб не заважати швидко
    відповідати на питання опитування.
    """

    def __init__(self, rate: float):
        self.rate = rate
        self._last_seen: dict[int, float] = {}
        self._warned: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get('event_from_user')
        if user is not None and isinstance(event, Message):
            now = time.monotonic()
            last = self._last_seen.get(user.id, 0.0)
            self._last_seen[user.id] = now
            if now - last < self.rate:
                # попереджаємо не частіше ніж раз на 3 секунди, щоб не флудити у відповідь
                if now - self._warned.get(user.id, 0.0) > 3:
                    self._warned[user.id] = now
                    await event.answer(texts.THROTTLED)
                return None
        return await handler(event, data)
