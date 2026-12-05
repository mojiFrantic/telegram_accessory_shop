from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import STATUSES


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


def admin_menu_kb():
    builder = InlineKeyboardBuilder()
    builder.button(text="⏳ سفارش‌های در انتظار", callback_data="orders:pending")
    builder.button(text="📋 همه سفارش‌ها", callback_data="orders:all")
    builder.button(text="➕ افزودن محصول", callback_data="admin_add_product")
    builder.button(text="🗂 مدیریت محصولات", callback_data="admin_products")
    builder.adjust(1)
    return builder.as_markup()

def orders_list_kb(orders):
    builder = InlineKeyboardBuilder()
    for o in orders:
        builder.button(
            text=f"#{o.id} | {o.name} | {o.total:,} | {STATUSES[o.status]}",
            callback_data=f"order:{o.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


def order_manage_kb(order_id: int):
    builder = InlineKeyboardBuilder()
    for key, title in STATUSES.items():
        builder.button(text=title, callback_data=f"ostatus:{order_id}:{key}")
    builder.button(text="⬅️ بازگشت به لیست", callback_data="orders:all")
    builder.adjust(2)
    return builder.as_markup()


def category_pick_kb(prefix: str):
    builder = InlineKeyboardBuilder()
    for key, title in CATEGORIES.items():
        builder.button(text=title, callback_data=f"{prefix}:{key}")
    builder.adjust(2)
    return builder.as_markup()


def products_delete_kb(products):
    builder = InlineKeyboardBuilder()
    for p in products:
        builder.button(text=f"🗑 {p.name}", callback_data=f"pdel:{p.id}")
    builder.adjust(1)
    return builder.as_markup()


def pay_kb(order_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="📤 ارسال رسید پرداخت", callback_data=f"pay:{order_id}")
    return builder.as_markup()


def receipt_review_kb(order_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ تأیید پرداخت", callback_data=f"payok:{order_id}")
    builder.button(text="❌ رد رسید", callback_data=f"payno:{order_id}")
    builder.adjust(2)
    return builder.as_markup()