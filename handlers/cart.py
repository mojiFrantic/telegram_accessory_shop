from aiogram import F, Router
from aiogram.types import CallbackQuery

from database import add_to_cart, clear_cart, get_cart, remove_from_cart
from keyboards import cart_kb
from aiogram.exceptions import TelegramBadRequest

router = Router()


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


@router.callback_query(F.data == "cart")
async def show_cart(callback: CallbackQuery):
    text, kb = await render_cart(callback.from_user.id)
    await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("add:"))
async def add_item(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    await add_to_cart(callback.from_user.id, product_id)
    await callback.answer("به سبد خرید اضافه شد ✅")


@router.callback_query(F.data.startswith("remove:"))
async def remove_item(callback: CallbackQuery):
    product_id = int(callback.data.split(":")[1])
    await remove_from_cart(callback.from_user.id, product_id)

    text, kb = await render_cart(callback.from_user.id)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise
    await callback.answer("حذف شد")


@router.callback_query(F.data == "clear_cart")
async def clear_user_cart(callback: CallbackQuery):
    await clear_cart(callback.from_user.id)
    await callback.message.answer("سبد خرید خالی شد 🗑")
    await callback.answer()
