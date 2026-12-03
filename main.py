import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from dotenv import load_dotenv
from aiogram.client.session.aiohttp import AiohttpSession
from keyboards import CATEGORIES, main_menu_kb
from database import init_db, seed_products, get_products_by_category

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
PROXY_URL = os.getenv("PROXY_URL")

session = AiohttpSession(proxy=PROXY_URL) if PROXY_URL else None
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "سلام! به فروشگاه اکسسوری خوش اومدی 💍\nیه دسته رو انتخاب کن:",
        reply_markup=main_menu_kb(),
    )

@dp.callback_query(F.data.startswith("category:"))
async def show_category(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    products = await get_products_by_category(key)

    if not products:
        await callback.message.answer(
            f"فعلاً محصولی در دسته‌ی {CATEGORIES[key]} نداریم"
        )

    for p in products:
        await callback.message.answer_photo(
            photo=p.photo,
            caption=f"{p.name}\n\n{p.description}\n\n💰 قیمت: {p.price:,} تومان",
        )
    await callback.answer()

@dp.callback_query(F.data=="cart")
async def show_cart(callback: CallbackQuery):
    await callback.message.answer(
        "سبد خرید شما خالی است"
    )
    await callback.answer()

async def main():
    await init_db()
    await seed_products()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())