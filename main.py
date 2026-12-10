import asyncio
import logging
from logging.handlers import RotatingFileHandler
from middlewares import ThrottlingMiddleware
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import ErrorEvent
import config
from database import init_db
from handlers import admin, cart, order, user


def setup_logging():
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(fmt)

    file = RotatingFileHandler(
        "bot.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file.setFormatter(fmt)

    logging.basicConfig(level=logging.INFO, handlers=[console, file])


setup_logging()
logger = logging.getLogger(__name__)

session = AiohttpSession(proxy=config.PROXY_URL) if config.PROXY_URL else None
bot = Bot(token=config.BOT_TOKEN, session=session)
dp = Dispatcher()

dp.include_router(user.router)
dp.include_router(cart.router)
dp.include_router(order.router)
dp.include_router(admin.router)


throttle = ThrottlingMiddleware(limit=10, window=5, block_time=10, exempt_ids=[config.ADMIN_ID])
dp.message.outer_middleware(throttle)
dp.callback_query.outer_middleware(throttle)


@dp.error()
async def on_error(event: ErrorEvent, bot: Bot):
    logger.error("Unhandled error", exc_info=event.exception)
    update = event.update

    try:
        if update.callback_query:
            await update.callback_query.answer(
                "خطایی پیش اومد، دوباره امتحان کن", show_alert=True
            )
        elif update.message:
            await update.message.answer(
                "⚠️ خطایی پیش اومد. دوباره امتحان کن یا /start بزن."
            )
    except Exception:
        logger.exception("Failed to notify user about error")

    if config.ADMIN_ID:
        try:
            text = f"🚨 خطا: {type(event.exception).__name__}: {event.exception}"
            await bot.send_message(config.ADMIN_ID, text[:4000])
        except Exception:
            logger.exception("Failed to notify admin about error")


async def main():
    logger.info("Bot is starting...")
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())