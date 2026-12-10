import time
from collections import defaultdict, deque
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, limit=10, window=5.0, block_time=10.0, exempt_ids=()):
        self.limit = limit
        self.window = window
        self.block_time = block_time
        self.exempt = set(exempt_ids)
        self.hits = defaultdict(deque)   # user_id -> زمان رویدادهای اخیر
        self.blocked_until = {}          # user_id -> زمان پایان بلاک

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or user.id in self.exempt:
            return await handler(event, data)

        now = time.monotonic()
        if len(self.hits) + len(self.blocked_until) > 5000:
            self._cleanup(now)

        # کاربر الان بلاکه: بی‌صدا نادیده بگیر
        if now < self.blocked_until.get(user.id, 0.0):
            await self._drop(event)
            return

        q = self.hits[user.id]
        while q and now - q[0] > self.window:
            q.popleft()

        if len(q) >= self.limit:
            self.blocked_until[user.id] = now + self.block_time
            q.clear()
            await self._warn(event)
            return

        q.append(now)
        return await handler(event, data)

    async def _warn(self, event: TelegramObject):
        text = f"⏳ خیلی سریع بود! تا {int(self.block_time)} ثانیه پیام‌هات نادیده گرفته می‌شن."
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
        elif isinstance(event, Message):
            await event.answer(text)

    async def _drop(self, event: TelegramObject):
        if isinstance(event, CallbackQuery):
            await event.answer()  # فقط برای تموم شدن لودینگ دکمه

    def _cleanup(self, now: float):
        for uid in [u for u, q in self.hits.items() if not q or now - q[-1] > self.window]:
            del self.hits[uid]
        for uid in [u for u, t in self.blocked_until.items() if now >= t]:
            del self.blocked_until[uid]