import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from dotenv import load_dotenv
from aiogram.client.session.aiohttp import AiohttpSession
from database import (
    init_db, seed_products, get_products_by_category,
    add_to_cart, get_cart, clear_cart, remove_from_cart, create_order,
)
from keyboards import CATEGORIES, main_menu_kb, product_kb, cart_kb



load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
PROXY_URL = os.getenv("PROXY_URL")

session = AiohttpSession(proxy=PROXY_URL) if PROXY_URL else None
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()


class OrderForm(StatesGroup):
    name = State()
    phone = State()
    address = State()


@dp.callback_query(F.data == "checkout")
async def start_checkout(callback: CallbackQuery, state: FSMContext):
    items = await get_cart(callback.from_user.id)
    if not items:
        await callback.answer("سبد خرید شما خالی است", show_alert=True)
        return

    await state.set_state(OrderForm.name)
    await callback.message.answer(
        "اسم و نام خانوادگی خودت رو بنویس:\n(برای انصراف /cancel رو بفرست)"
    )
    await callback.answer()


@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("ثبت سفارش لغو شد.")


@dp.message(OrderForm.name, F.text)
async def get_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(OrderForm.phone)
    await message.answer("شماره تماس رو بنویس (مثلاً 09123456789):")


@dp.message(OrderForm.phone, F.text)
async def get_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    if not (phone.isdigit() and len(phone) == 11 and phone.startswith("09")):
        await message.answer("شماره معتبر نیست. دوباره بنویس (مثلاً 09123456789):")
        return

    await state.update_data(phone=phone)
    await state.set_state(OrderForm.address)
    await message.answer("آدرس کامل پستی رو بنویس:")


@dp.message(OrderForm.address, F.text)
async def get_address(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    result = await create_order(
        message.from_user.id, data["name"], data["phone"], message.text
    )
    if result is None:
        await message.answer("سبد خرید شما خالی است.")
        return
    order, items = result

    lines = "\n".join(
        f"• {name} × {qty} = {price * qty:,} تومان" for name, price, qty in items
    )
    await message.answer(
        f"✅ سفارش شماره {order.id} ثبت شد.\n\n{lines}\n\n"
        f"💰 جمع کل: {order.total:,} تومان\n\nبه‌زودی باهات تماس می‌گیریم."
    )

    if ADMIN_ID:
        await bot.send_message(
            ADMIN_ID,
            f"🔔 سفارش جدید #{order.id}\n"
            f"👤 {order.name}\n📞 {order.phone}\n📍 {order.address}\n\n"
            f"{lines}\n\n💰 {order.total:,} تومان",
        )


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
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