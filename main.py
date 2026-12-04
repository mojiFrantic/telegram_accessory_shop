import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from dotenv import load_dotenv
from aiogram.client.session.aiohttp import AiohttpSession
from database import (
    init_db, seed_products, get_products_by_category,
    add_to_cart, get_cart, clear_cart, remove_from_cart,
)
from keyboards import CATEGORIES, main_menu_kb, product_kb, cart_kb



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
            reply_markup=product_kb(p.id),
        )
    await callback.answer()


async def render_cart(user_id: int):
    items = await get_cart(user_id)
    if not items:
        return "سبد خرید شما خالی است", None

    lines = []
    total = 0
    for item, product in items:
        subtotal = product.price * item.quantity
        total += subtotal
        lines.append(f"• {product.name} × {item.quantity} = {subtotal:,} تومان")

    text = "🛒 سبد خرید شما:\n\n" + "\n".join(lines)
    text += f"\n\n💰 جمع کل: {total:,} تومان"
    return text, cart_kb(items)


@dp.callback_query(F.data == "cart")
async def show_cart(callback: CallbackQuery):
    text, kb = await render_cart(callback.from_user.id)
    await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


async def main():
    await init_db()
    await seed_products()
    await dp.start_polling(bot)


@dp.callback_query(F.data.startswith("add:"))
async def add_item(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    await add_to_cart(callback.from_user.id, product_id)
    await callback.answer("به سبد خرید اضافه شد ✅")


@dp.callback_query(F.data.startswith("remove:"))
async def remove_item(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    await remove_from_cart(callback.from_user.id, product_id)

    text, kb = await render_cart(callback.from_user.id)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer("حذف شد")


@dp.callback_query(F.data == "clear_cart")
async def clear_user_cart(callback: CallbackQuery):
    await clear_cart(callback.from_user.id)
    await callback.message.answer("سبد خرید خالی شد 🗑")
    await callback.answer()

if __name__ == "__main__":
    asyncio.run(main())