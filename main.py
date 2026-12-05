import asyncio
import os
import logging
from logging.handlers import RotatingFileHandler

from aiogram.exceptions import TelegramForbiddenError
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, ErrorEvent
from dotenv import load_dotenv
from aiogram.client.session.aiohttp import AiohttpSession
from database import (
    init_db, seed_products, get_products_by_category,
    add_to_cart, get_cart, clear_cart, remove_from_cart,
    create_order, get_orders, get_order, set_order_status,
    STATUSES, add_product, delete_product,
)
from keyboards import (
    CATEGORIES, main_menu_kb, product_kb, cart_kb, admin_menu_kb,
    orders_list_kb, order_manage_kb,category_pick_kb, products_delete_kb,
    receipt_review_kb, pay_kb
)



load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise SystemExit("BOT_TOKEN توی فایل .env تنظیم نشده است")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
is_admin = F.from_user.id == ADMIN_ID
PROXY_URL = os.getenv("PROXY_URL")
CARD_NUMBER = os.getenv("CARD_NUMBER", "")
CARD_OWNER = os.getenv("CARD_OWNER", "")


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


session = AiohttpSession(proxy=PROXY_URL) if PROXY_URL else None
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()


def format_order(order, items):
    lines = "\n".join(
        f"• {i.product_name} × {i.quantity} = {i.price * i.quantity:,} تومان"
        for i in items
    )
    return (
        f"📦 سفارش #{order.id}\n"
        f"وضعیت: {STATUSES[order.status]}\n\n"
        f"👤 {order.name}\n📞 {order.phone}\n📍 {order.address}\n\n"
        f"{lines}\n\n💰 جمع کل: {order.total:,} تومان"
    )


def to_english_digits(text: str) -> str:
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))


class ProductForm(StatesGroup):
    name = State()
    price = State()
    description = State()
    photo = State()


class PaymentForm(StatesGroup):
    receipt = State()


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

    logger.info("Order #%s created by user %s, total=%s",
            order.id, message.from_user.id, order.total)

    lines = "\n".join(
        f"• {name} × {qty} = {price * qty:,} تومان" for name, price, qty in items
    )
    await message.answer(
        f"✅ سفارش شماره {order.id} ثبت شد.\n\n{lines}\n\n"
        f"💰 جمع کل: {order.total:,} تومان\n\nبه‌زودی باهات تماس می‌گیریم."
    )

    await message.answer(
        f"💳 پرداخت کارت‌به‌کارت\n\n"
        f"مبلغ: {order.total:,} تومان\n"
        f"شماره کارت: <code>{CARD_NUMBER}</code>\n"
        f"به نام: {CARD_OWNER}\n\n"
        "بعد از واریز، روی دکمه‌ی زیر بزن و عکس رسید رو بفرست.",
        parse_mode="HTML",
        reply_markup=pay_kb(order.id),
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


@dp.error()
async def on_error(event: ErrorEvent):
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

    if ADMIN_ID:
        try:
            text = f"🚨 خطا: {type(event.exception).__name__}: {event.exception}"
            await bot.send_message(ADMIN_ID, text[:4000])
        except Exception:
            logger.exception("Failed to notify admin about error")
            

async def main():
    logger.info("Bot is starting...")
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


@dp.message(Command("admin"), is_admin)
async def admin_panel(message: Message):
    await message.answer("پنل مدیریت 🛠", reply_markup=admin_menu_kb())


@dp.callback_query(F.data.startswith("orders:"), is_admin)
async def list_orders(callback: CallbackQuery):
    status = callback.data.split(":")[1]
    orders = await get_orders(None if status == "all" else status)

    if not orders:
        await callback.answer("سفارشی وجود ندارد", show_alert=True)
        return

    await callback.message.answer("سفارش‌ها:", reply_markup=orders_list_kb(orders))
    await callback.answer()


@dp.callback_query(F.data.startswith("order:"), is_admin)
async def view_order(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    result = await get_order(order_id)
    if result is None:
        await callback.answer("سفارش پیدا نشد", show_alert=True)
        return

    order, items = result
    await callback.message.edit_text(
        format_order(order, items), reply_markup=order_manage_kb(order.id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("ostatus:"), is_admin)
async def change_status(callback: CallbackQuery):
    _, order_id, status = callback.data.split(":")
    order_id = int(order_id)

    result = await get_order(order_id)
    if result is None or status not in STATUSES:
        await callback.answer("خطا", show_alert=True)
        return
    if result[0].status == status:
        await callback.answer("این وضعیت از قبل ثبت شده")
        return

    order = await set_order_status(order_id, status)

    try:
        await bot.send_message(
            order.user_id,
            f"وضعیت سفارش #{order.id} شما تغییر کرد:\n{STATUSES[status]}",
        )
    except TelegramForbiddenError:
        await callback.message.answer("⚠️ مشتری ربات رو بلاک کرده؛ پیام نرسید.")

    order, items = await get_order(order_id)
    await callback.message.edit_text(
        format_order(order, items), reply_markup=order_manage_kb(order.id)
    )
    await callback.answer("وضعیت تغییر کرد ✅")


@dp.callback_query(F.data == "admin_add_product", is_admin)
async def add_product_start(callback: CallbackQuery):
    await callback.message.answer(
        "محصول توی کدوم دسته باشه؟", reply_markup=category_pick_kb("newcat")
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("newcat:"), is_admin)
async def add_product_category(callback: CallbackQuery, state: FSMContext):
    key = callback.data.split(":")[1]
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return
    await state.update_data(category=key)
    await state.set_state(ProductForm.name)
    await callback.message.answer("اسم محصول رو بنویس:\n(برای انصراف /cancel)")
    await callback.answer()


@dp.message(ProductForm.name, F.text, is_admin)
async def product_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(ProductForm.price)
    await message.answer("قیمت رو به تومان و فقط با عدد بنویس:")


@dp.message(ProductForm.price, F.text, is_admin)
async def product_price(message: Message, state: FSMContext):
    text = to_english_digits(message.text).replace(",", "").strip()
    if not text.isdigit() or int(text) <= 0:
        await message.answer("قیمت معتبر نیست. فقط عدد بنویس (مثلاً 450000):")
        return
    await state.update_data(price=int(text))
    await state.set_state(ProductForm.description)
    await message.answer("توضیحات محصول رو بنویس:")


@dp.message(ProductForm.description, F.text, is_admin)
async def product_description(message: Message, state: FSMContext):
    await state.update_data(description=message.text)
    await state.set_state(ProductForm.photo)
    await message.answer("حالا عکس محصول رو بفرست:")


@dp.message(ProductForm.photo, F.photo, is_admin)
async def product_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    await add_product(
        data["category"], data["name"], data["price"],
        data["description"], message.photo[-1].file_id,
    )
    await message.answer(f"✅ محصول «{data['name']}» اضافه شد.")


@dp.message(ProductForm.photo, is_admin)
async def product_photo_invalid(message: Message):
    await message.answer("لطفاً یه عکس بفرست (نه فایل یا متن).")


@dp.callback_query(F.data == "admin_products", is_admin)
async def manage_products(callback: CallbackQuery):
    await callback.message.answer(
        "کدوم دسته؟", reply_markup=category_pick_kb("pcat")
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("pcat:"), is_admin)
async def list_products_admin(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    products = await get_products_by_category(key)
    if not products:
        await callback.answer("این دسته محصولی ندارد", show_alert=True)
        return
    await callback.message.answer(
        "برای حذف روی محصول بزن:", reply_markup=products_delete_kb(products)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("pdel:"), is_admin)
async def delete_product_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    ok = await delete_product(product_id)
    if ok:
        await callback.message.edit_text("🗑 محصول حذف شد.")
    await callback.answer("انجام شد" if ok else "محصول پیدا نشد")
    

@dp.callback_query(F.data.startswith("pay:"))
async def start_payment(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[1])
    result = await get_order(order_id)

    if result is None or result[0].user_id != callback.from_user.id:
        await callback.answer("سفارش پیدا نشد", show_alert=True)
        return
    if result[0].status != "pending":
        await callback.answer("این سفارش دیگه در انتظار پرداخت نیست", show_alert=True)
        return

    await state.set_state(PaymentForm.receipt)
    await state.update_data(order_id=order_id)
    await callback.message.answer("عکس رسید پرداخت رو بفرست:\n(برای انصراف /cancel)")
    await callback.answer()


@dp.message(PaymentForm.receipt, F.photo)
async def get_receipt(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    result = await get_order(data["order_id"])
    if result is None:
        await message.answer("سفارش پیدا نشد.")
        return
    order, _ = result

    await bot.send_photo(
        ADMIN_ID,
        message.photo[-1].file_id,
        caption=f"🧾 رسید پرداخت برای سفارش #{order.id}\n"
                f"👤 {order.name}\n💰 {order.total:,} تومان",
        reply_markup=receipt_review_kb(order.id),
    )
    await message.answer("رسیدت ارسال شد. بعد از بررسی بهت خبر می‌دیم ✅")


@dp.message(PaymentForm.receipt)
async def receipt_invalid(message: Message):
    await message.answer("لطفاً عکس رسید رو بفرست (نه متن یا فایل).")


@dp.callback_query(F.data.startswith("payok:"), is_admin)
async def approve_payment(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    result = await get_order(order_id)

    if result is None or result[0].status != "pending":
        await callback.answer("این سفارش قبلاً بررسی شده", show_alert=True)
        return

    order = await set_order_status(order_id, "paid")
    logger.info("Payment approved for order #%s", order.id)
    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n✅ تأیید شد", reply_markup=None
    )
    try:
        await bot.send_message(
            order.user_id, f"✅ پرداخت سفارش #{order.id} تأیید شد. ممنون از خریدت!"
        )
    except TelegramForbiddenError:
        await callback.message.answer("⚠️ مشتری ربات رو بلاک کرده؛ پیام نرسید.")
    await callback.answer("تأیید شد")


@dp.callback_query(F.data.startswith("payno:"), is_admin)
async def reject_payment(callback: CallbackQuery):
    order_id = int(callback.data.split(":")[1])
    result = await get_order(order_id)

    if result is None or result[0].status != "pending":
        await callback.answer("این سفارش قبلاً بررسی شده", show_alert=True)
        return

    logger.info("Payment rejected for order #%s", order_id)

    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n❌ رد شد", reply_markup=None
    )
    try:
        await bot.send_message(
            result[0].user_id,
            f"❌ رسید سفارش #{order_id} تأیید نشد. "
            "اگه پرداخت کردی دوباره رسید واضح‌تری بفرست.",
            reply_markup=pay_kb(order_id),
        )
    except TelegramForbiddenError:
        await callback.message.answer("⚠️ مشتری ربات رو بلاک کرده؛ پیام نرسید.")
    await callback.answer("رد شد")


if __name__ == "__main__":
    asyncio.run(main())