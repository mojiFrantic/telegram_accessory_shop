from aiogram.utils.keyboard import InlineKeyboardBuilder

CATEGORIES = {
    "necklace": "گردنبند 📿",
    "bracelet": "دستبند ⌚",
    "earring": "گوشواره 💎",
    "ring": "انگشتر 💍",
    "watch":"ساعت ⌚"
}


def main_menu_kb():
    builder = InlineKeyboardBuilder()
    for key, title in CATEGORIES.items():
        builder.button(text=title, callback_data=f"category:{key}")
    builder.button(text="🛒 سبد خرید", callback_data="cart")
    builder.adjust(2)
    return builder.as_markup()


def product_kb(product_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ افزودن به سبد", callback_data=f"add:{product_id}")
    builder.button(text="🛒 مشاهده سبد", callback_data="cart")
    return builder.as_markup()


def cart_kb(items):
    builder = InlineKeyboardBuilder()
    for item, product in items:
        builder.button(
            text=f"➖ حذف {product.name}",
            callback_data=f"remove:{product.id}",
        )
    builder.button(text="🗑 خالی کردن سبد", callback_data="clear_cart")
    builder.button(text="✅ ثبت سفارش", callback_data="checkout")
    builder.adjust(1)
    return builder.as_markup()