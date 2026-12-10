from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID, CARD_NUMBER, CARD_OWNER
from database import OutOfStock, create_order, get_cart, get_order
from keyboards import pay_kb, receipt_review_kb
from states import OrderForm, PaymentForm
from utils import to_english_digits
import logging

router = Router()
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "checkout")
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


@router.callback_query(F.data.startswith("pay:"))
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


@router.message(OrderForm.name, F.text, ~F.text.startswith("/"))
async def get_name(message: Message, state: FSMContext):
    if len(message.text) > 100:
        await message.answer("اسم خیلی طولانیه (حداکثر ۱۰۰ کاراکتر). دوباره بنویس:")
        return
    await state.update_data(name=message.text)
    await state.set_state(OrderForm.phone)
    await message.answer("شماره تماس رو بنویس (مثلاً 09123456789):")


@router.message(OrderForm.phone, F.text)
async def get_phone(message: Message, state: FSMContext):
    phone = to_english_digits(message.text).strip()
    if not (phone.isdigit() and len(phone) == 11 and phone.startswith("09")):
        await message.answer("شماره معتبر نیست. دوباره بنویس (مثلاً 09123456789):")
        return

    await state.update_data(phone=phone)
    await state.set_state(OrderForm.address)
    await message.answer("آدرس کامل پستی رو بنویس:")


@router.message(OrderForm.address, F.text)
async def get_address(message: Message, state: FSMContext):
    data = await state.get_data()

    if len(message.text) > 500:
        await message.answer("آدرس خیلی طولانیه (حداکثر ۵۰۰ کاراکتر). کوتاه‌ترش کن:")
        return
    
    await state.clear()

    try:
        result = await create_order(
            message.from_user.id, data["name"], data["phone"], message.text
        )
    except OutOfStock as e:
        names = "\n".join(f"• {n}" for n in e.names)
        await message.answer(
            f"😔 موجودی این محصولات کافی نیست:\n{names}\n\n"
            "از «🛒 سبد خرید» تعدادشون رو اصلاح کن و دوباره سفارش بده."
        )
        return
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
        try:
            await message.bot.send_message(
                ADMIN_ID,
                f"🔔 سفارش جدید #{order.id}\n"
                f"👤 {order.name}\n📞 {order.phone}\n📍 {order.address}\n\n"
                f"{lines}\n\n💰 {order.total:,} تومان",
            )
        except Exception:
            logger.exception("Failed to notify admin about order #%s", order.id)


@router.message(PaymentForm.receipt, F.photo)
async def get_receipt(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    result = await get_order(data["order_id"])
    if result is None:
        await message.answer("سفارش پیدا نشد.")
        return
    order, _ = result

    try:
        await message.bot.send_photo(
            ADMIN_ID,
            message.photo[-1].file_id,
            caption=f"🧾 رسید پرداخت برای سفارش #{order.id}\n"
                    f"👤 {order.name}\n💰 {order.total:,} تومان",
            reply_markup=receipt_review_kb(order.id),
        )
    except Exception:
        logger.exception("Failed to forward receipt for order #%s", order.id)
        await message.answer(
            "ارسال رسید ناموفق بود. دوباره امتحان کن:",
            reply_markup=pay_kb(order.id),
        )
        return
    await message.answer("رسیدت ارسال شد. بعد از بررسی بهت خبر می‌دیم ✅")

@router.message(PaymentForm.receipt)
async def receipt_invalid(message: Message):
    await message.answer("لطفاً عکس رسید رو بفرست (نه متن یا فایل).")
