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