from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, InputMediaPhoto
from aiogram.exceptions import TelegramBadRequest
from utils import safe_delete
from config import SUPPORT_USERNAME
from database import STATUSES, get_product_page, get_user_orders, get_product, search_products
from states import SearchForm
from keyboards import (
    BTN_ORDERS, BTN_PRODUCTS, BTN_SUPPORT, CATEGORIES, main_menu_kb,
    my_orders_kb, product_page_kb, reply_menu_kb, BTN_SEARCH, product_card_kb, search_results_kb
)


router = Router()


def product_caption(p) -> str:
    text = f"{p.name}\n\n{p.description}\n\n💰 قیمت: {p.price:,} تومان"
    if p.stock <= 0:
        text += "\n❌ ناموجود"
    elif p.stock <= 3:
        text += f"\n⚠️ فقط {p.stock} عدد باقی مونده"
    return text


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "سلام! به فروشگاه اکسسوری خوش اومدی 💍",
        reply_markup=reply_menu_kb(),
    )
    await message.answer("یه دسته رو انتخاب کن:", reply_markup=main_menu_kb())


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("عملیات لغو شد.")


@router.message(F.text == BTN_PRODUCTS)
async def menu_products(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("یه دسته رو انتخاب کن:", reply_markup=main_menu_kb())


@router.message(F.text == BTN_ORDERS)
async def my_orders(message: Message, state: FSMContext):
    await state.clear()
    orders = await get_user_orders(message.from_user.id)
    if not orders:
        await message.answer("هنوز سفارشی ثبت نکردی.")
        return

    lines = [
        f"#{o.id} | {o.total:,} تومان | {STATUSES[o.status]}" for o in orders
    ]
    await message.answer(
        "📦 سفارش‌های اخیر تو:\n\n" + "\n".join(lines),
        reply_markup=my_orders_kb(orders),
    )


@router.message(F.text == BTN_SUPPORT)
async def support(message: Message, state: FSMContext):
    await state.clear()
    if SUPPORT_USERNAME:
        await message.answer(f"برای ارتباط با پشتیبانی پیام بده به: @{SUPPORT_USERNAME}")
    else:
        await message.answer("پشتیبانی به‌زودی فعال می‌شه.")
        

@router.message(F.text == BTN_SEARCH)
async def search_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(SearchForm.query)
    await message.answer(
        "🔍 اسم محصول (یا بخشی از اسم یا توضیحاتش) رو بنویس:\n(برای انصراف /cancel)"
    )


@router.message(SearchForm.query, F.text, ~F.text.startswith("/"))
async def search_run(message: Message, state: FSMContext):
    query = message.text.strip()
    if len(query) > 50:
        await message.answer("عبارت خیلی طولانیه (حداکثر ۵۰ کاراکتر). کوتاه‌ترش کن:")
        return

    products = await search_products(query)
    if not products:
        await message.answer(
            "چیزی پیدا نشد 😕 یه عبارت کوتاه‌تر یا متفاوت امتحان کن:\n(برای انصراف /cancel)"
        )
        return

    await state.clear()
    note = "\nفقط ۱۰ نتیجه‌ی اول نشون داده شد؛ دقیق‌تر بنویس." if len(products) == 10 else ""
    await message.answer(
        f"🔍 {len(products)} نتیجه برای «{query}»:{note}",
        reply_markup=search_results_kb(products),
    )


@router.callback_query(F.data.startswith("item:"))
async def show_item(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    p = await get_product(product_id)
    if p is None:
        await callback.answer("محصول پیدا نشد", show_alert=True)
        return

    await callback.message.answer_photo(
        photo=p.photo,
        caption=product_caption(p),
        reply_markup=product_card_kb(p.id, p.stock),
    )
    await callback.answer()

    
@router.callback_query(F.data.startswith("category:"))
async def show_category(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return

    p, total, page = await get_product_page(key, 0)
    if p is None:
        await callback.answer("فعلاً محصولی در این دسته نداریم", show_alert=True)
        return

    await callback.message.answer_photo(
        photo=p.photo,
        caption=product_caption(p),
        reply_markup=product_page_kb(p.id, key, page, total, p.stock),
    )
    await safe_delete(callback.message)
    await callback.answer()


@router.callback_query(F.data.startswith("page:"))
async def change_page(callback: CallbackQuery):
    _, key, page = callback.data.split(":")
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return

    p, total, page = await get_product_page(key, int(page))
    if p is None:
        await callback.answer("محصولی پیدا نشد", show_alert=True)
        return
    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(media=p.photo, caption=product_caption(p)),
            reply_markup=product_page_kb(p.id, key, page, total, p.stock),
        )
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise
    await callback.answer()


@router.callback_query(F.data == "home")
async def go_home(callback: CallbackQuery):
    await callback.message.answer(
        "یه دسته رو انتخاب کن:", reply_markup=main_menu_kb()
    )
    await safe_delete(callback.message)
    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()