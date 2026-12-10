from aiogram import F, Router
from aiogram.exceptions import TelegramForbiddenError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
import logging

from config import ADMIN_ID, MAX_PRICE, MAX_STOCK
from database import (
    STATUSES, add_product, delete_product, get_order, get_orders,
    get_products_by_category, set_order_status, update_product, get_product,
)
from keyboards import (
    CATEGORIES, EDIT_FIELDS, admin_menu_kb, category_pick_kb, order_manage_kb,
    orders_list_kb, pay_kb, confirm_delete_kb, receipt_review_kb,
    products_admin_kb, product_manage_kb, 
    back_to_product_kb,
)
from states import ProductForm, EditProduct
from utils import parse_int, safe_delete, to_english_digits

router = Router()
router.message.filter(F.from_user.id == ADMIN_ID)
router.callback_query.filter(F.from_user.id == ADMIN_ID)
logger = logging.getLogger(__name__)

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


def admin_product_caption(p) -> str:
    return (
        f"🏷 {p.name}\n\n{p.description}\n\n"
        f"💰 قیمت: {p.price:,} تومان\n📦 موجودی: {p.stock} عدد"
    )


@router.message(Command("admin"))
async def admin_panel(message: Message):
    await message.answer("پنل مدیریت 🛠", reply_markup=admin_menu_kb())


@router.callback_query(F.data.startswith("orders:"))
async def list_orders(callback: CallbackQuery):
    status = callback.data.split(":")[1]
    orders = await get_orders(None if status == "all" else status)

    if not orders:
        await callback.answer("سفارشی وجود ندارد", show_alert=True)
        return

    await callback.message.answer("سفارش‌ها:", reply_markup=orders_list_kb(orders))
    await callback.answer()

@router.callback_query(F.data.startswith("order:"))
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


@router.callback_query(F.data.startswith("ostatus:"))
async def change_status(callback: CallbackQuery):
    _, order_id, status = callback.data.split(":")
    order_id = int(order_id)

    result = await get_order(order_id)
    if result is None or status not in STATUSES:
        await callback.answer("خطا", show_alert=True)
        return
    if result[0].status == "canceled":
        await callback.answer("سفارش لغو شده قابل تغییر نیست", show_alert=True)
        return
    if result[0].status == status:
        await callback.answer("این وضعیت از قبل ثبت شده")
        return

    order = await set_order_status(order_id, status)

    try:
        await callback.bot.send_message(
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


@router.callback_query(F.data.startswith("payno:"))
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
        await callback.bot.send_message(
            result[0].user_id,
            f"❌ رسید سفارش #{order_id} تأیید نشد. "
            "اگه پرداخت کردی دوباره رسید واضح‌تری بفرست.",
            reply_markup=pay_kb(order_id),
        )
    except TelegramForbiddenError:
        await callback.message.answer("⚠️ مشتری ربات رو بلاک کرده؛ پیام نرسید.")
    await callback.answer("رد شد")


@router.callback_query(F.data == "admin_add_product")
async def add_product_start(callback: CallbackQuery):
    await callback.message.answer(
        "محصول توی کدوم دسته باشه؟", reply_markup=category_pick_kb("newcat")
    )
    await callback.answer()


@router.callback_query(F.data.startswith("newcat:"))
async def add_product_category(callback: CallbackQuery, state: FSMContext):
    key = callback.data.split(":")[1]
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return
    await state.update_data(category=key)
    await state.set_state(ProductForm.name)
    await callback.message.answer("اسم محصول رو بنویس:\n(برای انصراف /cancel)")
    await callback.answer()


@router.message(ProductForm.name, F.text)
async def product_name(message: Message, state: FSMContext):
    if len(message.text) > 100:
        await message.answer("اسم خیلی طولانیه (حداکثر ۱۰۰ کاراکتر). کوتاه‌ترش کن:")
        return
    await state.update_data(name=message.text)
    await state.set_state(ProductForm.price)
    await message.answer("قیمت رو به تومان و فقط با عدد بنویس:")


@router.message(ProductForm.price, F.text)
async def product_price(message: Message, state: FSMContext,):
    price = parse_int(message.text, 1, MAX_PRICE)
    if price is None:
        await message.answer("قیمت معتبر نیست. فقط عدد بنویس (مثلاً 450000):")
        return
    await state.update_data(price=price)
    await state.set_state(ProductForm.stock)
    await message.answer("موجودی (تعداد) رو بنویس:")


@router.message(ProductForm.stock, F.text)
async def product_stock(message: Message, state: FSMContext):
    stock = parse_int(message.text, 0, MAX_STOCK)
    if stock is None:
        await message.answer(f"عدد معتبر بنویس (۰ تا {MAX_STOCK}):")
        return
    await state.update_data(stock=stock)
    await state.set_state(ProductForm.description)
    await message.answer("توضیحات محصول رو بنویس:")


@router.message(ProductForm.description, F.text)
async def product_description(message: Message, state: FSMContext):
    if len(message.text) > 600:
        await message.answer("توضیحات خیلی طولانیه (حداکثر ۶۰۰ کاراکتر). کوتاه‌ترش کن:")
        return    
    await state.update_data(description=message.text)
    await state.set_state(ProductForm.photo)
    await message.answer("حالا عکس محصول رو بفرست:")


@router.message(ProductForm.photo, F.photo)
async def product_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    await add_product(
        data["category"], data["name"], data["price"],
        data["description"], message.photo[-1].file_id,
        stock=data["stock"],
    )
    await message.answer(f"✅ محصول «{data['name']}» اضافه شد.")


@router.message(ProductForm.photo)
async def product_photo_invalid(message: Message):
    await message.answer("لطفاً یه عکس بفرست (نه فایل یا متن).")


@router.callback_query(F.data == "admin_products")
async def manage_products(callback: CallbackQuery):
    await callback.message.answer(
        "کدوم دسته؟", reply_markup=category_pick_kb("pcat")
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pcat:"))
async def list_products_admin(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    products = await get_products_by_category(key)
    if not products:
        await callback.answer("این دسته محصولی ندارد", show_alert=True)
        return
    await callback.message.answer(
        "یه محصول رو انتخاب کن:", reply_markup=products_admin_kb(products)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pedit:"))
async def product_admin_page(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    p = await get_product(product_id)
    if p is None:
        await callback.answer("محصول پیدا نشد", show_alert=True)
        return

    await callback.message.answer_photo(
        photo=p.photo,
        caption=admin_product_caption(p),
        reply_markup=product_manage_kb(p.id),
    )
    await safe_delete(callback.message)
    await callback.answer()


@router.callback_query(F.data.startswith("pfield:"))
async def edit_field_start(callback: CallbackQuery, state: FSMContext):
    _, product_id, field = callback.data.split(":")
    if field not in EDIT_FIELDS:
        await callback.answer("فیلد نامعتبر", show_alert=True)
        return
    if await get_product(int(product_id)) is None:
        await callback.answer("محصول پیدا نشد", show_alert=True)
        return

    await state.update_data(product_id=int(product_id), field=field)
    if field == "photo":
        await state.set_state(EditProduct.photo)
        await callback.message.answer("عکس جدید رو بفرست:\n(برای انصراف /cancel)")
    else:
        await state.set_state(EditProduct.value)
        await callback.message.answer(
            f"مقدار جدید «{EDIT_FIELDS[field]}» رو بنویس:\n(برای انصراف /cancel)"
        )
    await callback.answer()


@router.message(EditProduct.value, F.text)
async def edit_field_value(message: Message, state: FSMContext):
    data = await state.get_data()
    field, product_id = data["field"], data["product_id"]
    text = message.text.strip()

    if field == "price":
        value = parse_int(text, 1, MAX_PRICE)
    elif field == "stock":
        value = parse_int(text, 0, MAX_STOCK)
    elif field == "name":
        value = text if 0 < len(text) <= 100 else None
    elif field == "description":
        value = text if 0 < len(text) <= 600 else None
    else:
        value = None

    if value is None:
        await message.answer("مقدار معتبر نیست. دوباره بنویس:")
        return

    await state.clear()
    ok = await update_product(product_id, field, value)
    if ok:
        logger.info("Product #%s: %s updated", product_id, field)
        await message.answer("✅ به‌روز شد.", reply_markup=back_to_product_kb(product_id))
    else:
        await message.answer("محصول پیدا نشد (احتمالاً حذف شده).")


@router.message(EditProduct.photo, F.photo)
async def edit_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    ok = await update_product(data["product_id"], "photo", message.photo[-1].file_id)
    if ok:
        logger.info("Product #%s: photo updated", data["product_id"])
        await message.answer(
            "✅ عکس عوض شد.", reply_markup=back_to_product_kb(data["product_id"])
        )
    else:
        await message.answer("محصول پیدا نشد (احتمالاً حذف شده).")


@router.message(EditProduct.photo)
async def edit_photo_invalid(message: Message):
    await message.answer("لطفاً یه عکس بفرست (نه فایل یا متن).")


@router.callback_query(F.data.startswith("pdel:"))
async def delete_confirm(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    p = await get_product(product_id)
    if p is None:
        await callback.answer("محصول پیدا نشد", show_alert=True)
        return

    await callback.message.edit_caption(
        caption=f"⚠️ مطمئنی می‌خوای «{p.name}» حذف بشه؟\nاین کار برگشت نداره.",
        reply_markup=confirm_delete_kb(product_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pdelok:"))
async def delete_product_handler(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    ok = await delete_product(product_id)
    if ok:
        logger.warning("Product #%s deleted", product_id)
        await callback.message.edit_caption(caption="🗑 محصول حذف شد.", reply_markup=None)
    await callback.answer("انجام شد" if ok else "محصول پیدا نشد")


@router.callback_query(F.data.startswith("payok:"))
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
        await callback.bot.send_message(
            order.user_id, f"✅ پرداخت سفارش #{order.id} تأیید شد. ممنون از خریدت!"
        )
    except TelegramForbiddenError:
        await callback.message.answer("⚠️ مشتری ربات رو بلاک کرده؛ پیام نرسید.")
    await callback.answer("تأیید شد")
