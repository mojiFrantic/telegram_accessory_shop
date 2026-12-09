from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, InputMediaPhoto

from database import get_products_by_category

from aiogram.exceptions import TelegramBadRequest
from keyboards import CATEGORIES, main_menu_kb, product_page_kb
from utils import safe_delete

router = Router()


def product_caption(p) -> str:
    return f"{p.name}\n\n{p.description}\n\n💰 قیمت: {p.price:,} تومان"


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "سلام! به فروشگاه اکسسوری خوش اومدی 💍\nیه دسته رو انتخاب کن:",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("عملیات لغو شد.")


@router.callback_query(F.data.startswith("category:"))
async def show_category(callback: CallbackQuery):
    key = callback.data.split(":")[1]
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return

    products = await get_products_by_category(key)
    if not products:
        await callback.answer("فعلاً محصولی در این دسته نداریم", show_alert=True)
        return

    p = products[0]
    await callback.message.answer_photo(
        photo=p.photo,
        caption=product_caption(p),
        reply_markup=product_page_kb(p.id, key, 0, len(products)),
    )
    await safe_delete(callback.message)
    await callback.answer()


@router.callback_query(F.data.startswith("page:"))
async def change_page(callback: CallbackQuery):
    _, key, page = callback.data.split(":")
    if key not in CATEGORIES:
        await callback.answer("دسته نامعتبر", show_alert=True)
        return

    products = await get_products_by_category(key)
    if not products:
        await callback.answer("محصولی پیدا نشد", show_alert=True)
        return

    page = int(page) % len(products)
    p = products[page]
    try:
        await callback.message.edit_media(
            media=InputMediaPhoto(media=p.photo, caption=product_caption(p)),
            reply_markup=product_page_kb(p.id, key, page, len(products)),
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