from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import get_products_by_category
from keyboards import CATEGORIES, main_menu_kb, product_kb

router = Router()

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