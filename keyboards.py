from aiogram.utils.keyboard import InlineKeyboardBuilder
from database import STATUSES
from aiogram.types import InlineKeyboardButton, KeyboardButton, ReplyKeyboardMarkup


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


def product_page_kb(product_id: int, category: str, page: int, total: int, stock: int):
    builder = InlineKeyboardBuilder()
    if stock > 0:
        builder.row(
            InlineKeyboardButton(text="➕ افزودن به سبد", callback_data=f"add:{product_id}")
        )
    else:
        builder.row(InlineKeyboardButton(text="❌ ناموجود", callback_data="noop"))

    if total > 1:
        builder.row(
            InlineKeyboardButton(
                text="◀️ قبلی", callback_data=f"page:{category}:{(page - 1) % total}"
            ),
            InlineKeyboardButton(text=f"{page + 1}/{total}", callback_data="noop"),
            InlineKeyboardButton(
                text="بعدی ▶️", callback_data=f"page:{category}:{(page + 1) % total}"
            ),
        )

    builder.row(
        InlineKeyboardButton(text="🛒 سبد خرید", callback_data="cart"),
        InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="home"),
    )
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
    builder.button(text="🏠 منوی اصلی", callback_data="home")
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


EDIT_FIELDS = {
    "name": "✏️ اسم",
    "price": "💰 قیمت",
    "stock": "📦 موجودی",
    "description": "📝 توضیحات",
    "photo": "🖼 عکس",
}


def products_admin_kb(products):
    builder = InlineKeyboardBuilder()
    for p in products:
        builder.button(text=f"{p.name} | {p.stock} عدد", callback_data=f"pedit:{p.id}")
    builder.adjust(1)
    return builder.as_markup()


def product_manage_kb(product_id: int):
    builder = InlineKeyboardBuilder()
    for field, title in EDIT_FIELDS.items():
        builder.button(text=title, callback_data=f"pfield:{product_id}:{field}")
    builder.button(text="🗑 حذف محصول", callback_data=f"pdel:{product_id}")
    builder.adjust(2, 2, 1, 1)
    return builder.as_markup()


def confirm_delete_kb(product_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ بله، حذف کن", callback_data=f"pdelok:{product_id}")
    builder.button(text="❌ انصراف", callback_data=f"pedit:{product_id}")
    builder.adjust(2)
    return builder.as_markup()


def back_to_product_kb(product_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="↩️ بازگشت به محصول", callback_data=f"pedit:{product_id}")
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


BTN_PRODUCTS = "🛍 محصولات"
BTN_CART = "🛒 سبد خرید"
BTN_ORDERS = "📦 سفارش‌های من"
BTN_SUPPORT = "☎️ پشتیبانی"
BTN_SEARCH = "🔍 جستجو"


def reply_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_PRODUCTS), KeyboardButton(text=BTN_CART)],
            [KeyboardButton(text=BTN_ORDERS), KeyboardButton(text=BTN_SUPPORT)],
            [KeyboardButton(text=BTN_ORDERS), KeyboardButton(text=BTN_SUPPORT)],
            [KeyboardButton(text=BTN_SEARCH)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def my_orders_kb(orders):
    pending = [o for o in orders if o.status == "pending"]
    if not pending:
        return None
    builder = InlineKeyboardBuilder()
    for o in pending:
        builder.button(text=f"💳 پرداخت سفارش #{o.id}", callback_data=f"pay:{o.id}")
    builder.adjust(1)
    return builder.as_markup()


def search_results_kb(products):
    builder = InlineKeyboardBuilder()
    for p in products:
        mark = "❌ " if p.stock <= 0 else ""
        builder.button(
            text=f"{mark}{p.name[:40]} | {p.price:,}", callback_data=f"item:{p.id}"
        )
    builder.adjust(1)
    return builder.as_markup()


def product_card_kb(product_id: int, stock: int):
    builder = InlineKeyboardBuilder()
    if stock > 0:
        builder.button(text="➕ افزودن به سبد", callback_data=f"add:{product_id}")
    else:
        builder.button(text="❌ ناموجود", callback_data="noop")
    builder.button(text="🛒 سبد خرید", callback_data="cart")
    builder.button(text="🏠 منوی اصلی", callback_data="home")
    builder.adjust(1, 2)
    return builder.as_markup()