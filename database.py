from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from datetime import datetime
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy import ForeignKey, event, func, select, text, update, String, or_
from utils import normalize_fa

STATUSES = {
    "pending": "⏳ در انتظار",
    "paid": "💳 پرداخت شده",
    "shipped": "📦 ارسال شد",
    "done": "✅ تحویل شد",
    "canceled": "❌ لغو شده",
}


engine = create_async_engine("sqlite+aiosqlite:///shop.db")
async_session = async_sessionmaker(engine, expire_on_commit=False)


class OutOfStock(Exception):
    def __init__(self, names):
        self.names = names


@event.listens_for(engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str]
    name: Mapped[str]
    price: Mapped[int]
    stock: Mapped[int] = mapped_column(default=0)
    description: Mapped[str]
    photo: Mapped[str]


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(default=1)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    name: Mapped[str]
    phone: Mapped[str]
    address: Mapped[str]
    total: Mapped[int]
    status: Mapped[str] = mapped_column(default="pending")
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    product_id: Mapped[int | None] = mapped_column(default=None)    
    product_name: Mapped[str]
    price: Mapped[int]
    quantity: Mapped[int]


INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_products_category_id ON products (category, id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_cart_user_product ON cart_items (user_id, product_id)",
    "CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders (user_id, id)",
    "CREATE INDEX IF NOT EXISTS ix_orders_status_id ON orders (status, id)",
    "CREATE INDEX IF NOT EXISTS ix_order_items_order ON order_items (order_id)",
]


async def add_column_if_missing(conn, table: str, column: str, ddl: str):
    cols = (await conn.execute(text(f"PRAGMA table_info({table})"))).all()
    if column not in [c[1] for c in cols]:
        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


# اگه قبل از قید یکتایی ردیف تکراری ساخته شده باشه، فقط اولی می‌مونه
DEDUP_CART = """
DELETE FROM cart_items WHERE id NOT IN (
    SELECT MIN(id) FROM cart_items GROUP BY user_id, product_id
)
"""


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await add_column_if_missing(conn, "products", "stock", "INTEGER NOT NULL DEFAULT 10")
        await add_column_if_missing(conn, "order_items", "product_id", "INTEGER")        
        await conn.execute(text(DEDUP_CART))
        for stmt in INDEXES:
            await conn.execute(text(stmt))


async def get_products_by_category(category: str):
    async with async_session() as session:
        result = await session.scalars(
            select(Product).where(Product.category == category).order_by(Product.id)
        )
        return list(result)


async def get_product_page(category: str, page: int):
    async with async_session() as session:
        total = await session.scalar(
            select(func.count()).select_from(Product).where(Product.category == category)
        )
        if not total:
            return None, 0, 0

        page %= total
        product = await session.scalar(
            select(Product)
            .where(Product.category == category)
            .order_by(Product.id)
            .limit(1)
            .offset(page)
        )
        if product is None:  # بین دو کوئری یه محصول حذف شده
            return None, 0, 0
        return product, total, page


async def add_to_cart(user_id: int, product_id: int):
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if product is None:
            return "missing", 0
        if product.stock <= 0:
            return "out", 0

        current = await session.scalar(
            select(CartItem.quantity).where(
                CartItem.user_id == user_id, CartItem.product_id == product_id
            )
        ) or 0
        if current >= product.stock:
            return "max", product.stock

        stmt = insert(CartItem).values(
            user_id=user_id, product_id=product_id, quantity=1
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id", "product_id"],
            set_={"quantity": CartItem.quantity + 1},
        )
        await session.execute(stmt)
        await session.commit()
        return "ok", product.stock
    

async def get_cart(user_id: int):
    async with async_session() as session:
        result = await session.execute(
            select(CartItem, Product)
            .join(Product, CartItem.product_id == Product.id)
            .where(CartItem.user_id == user_id)
        )
        return result.all()


async def clear_cart(user_id: int):
    async with async_session() as session:
        items = await session.scalars(
            select(CartItem).where(CartItem.user_id == user_id)
        )
        for item in items:
            await session.delete(item)
        await session.commit()


async def remove_from_cart(user_id: int, product_id: int):
    async with async_session() as session:
        item = await session.scalar(
            select(CartItem).where(
                CartItem.user_id == user_id,
                CartItem.product_id == product_id,
            )
        )
        if not item:
            return
        if item.quantity > 1:
            item.quantity -= 1
        else:
            await session.delete(item)
        await session.commit()


async def create_order(user_id: int, name: str, phone: str, address: str):
    async with async_session() as session:
        rows = (await session.execute(
            select(CartItem, Product)
            .join(Product, CartItem.product_id == Product.id)
            .where(CartItem.user_id == user_id)
        )).all()

        if not rows:
            return None

        # ۱) رزرو موجودی (اتمی)
        short = []
        for cart_item, product in rows:
            result = await session.execute(
                update(Product)
                .where(Product.id == product.id, Product.stock >= cart_item.quantity)
                .values(stock=Product.stock - cart_item.quantity)
            )
            if result.rowcount == 0:
                short.append(product.name)
        if short:
            raise OutOfStock(short)

        # ۲) ساخت سفارش
        items = [(p.name, p.price, c.quantity) for c, p in rows]
        total = sum(price * qty for _, price, qty in items)

        order = Order(user_id=user_id, name=name, phone=phone,
                      address=address, total=total)
        session.add(order)
        await session.flush()  # برای اینکه order.id ساخته بشه

        # ۳) آیتم‌های سفارش و خالی کردن سبد
        for cart_item, product in rows:
            session.add(OrderItem(
                order_id=order.id, product_id=product.id,
                product_name=product.name, price=product.price,
                quantity=cart_item.quantity,
            ))
            await session.delete(cart_item)

        await session.commit()
        return order, items


async def get_orders(status: str | None = None, limit: int = 10):
    async with async_session() as session:
        query = select(Order).order_by(Order.id.desc()).limit(limit)
        if status:
            query = query.where(Order.status == status)
        return list(await session.scalars(query))


async def get_order(order_id: int):
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if not order:
            return None
        items = await session.scalars(
            select(OrderItem).where(OrderItem.order_id == order_id)
        )
        return order, list(items)


async def set_order_status(order_id: int, status: str):
    async with async_session() as session:
        order = await session.get(Order, order_id)
        if not order:
            return None
        
        if status == "canceled" and order.status != "canceled":
            items = await session.scalars(
                select(OrderItem).where(
                    OrderItem.order_id == order_id,
                    OrderItem.product_id.is_not(None),
                )
            )
            for item in items:
                await session.execute(
                    update(Product)
                    .where(Product.id == item.product_id)
                    .values(stock=Product.stock + item.quantity)
                )

        order.status = status
        await session.commit()
        return order


async def add_product(category, name, price, description, photo, stock=0):
    async with async_session() as session:
        session.add(Product(category=category, name=name, price=price,
                            description=description, photo=photo, stock=stock))
        await session.commit()


async def delete_product(product_id: int):
    async with async_session() as session:
        product = await session.get(Product, product_id)
        if not product:
            return False
        items = await session.scalars(
            select(CartItem).where(CartItem.product_id == product_id)
        )
        for item in items:
            await session.delete(item)
        await session.delete(product)
        await session.commit()
        return True


async def get_user_orders(user_id: int, limit: int = 10):
    async with async_session() as session:
        result = await session.scalars(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.id.desc())
            .limit(limit)
        )
        return list(result)


EDITABLE_FIELDS = {"name", "price", "stock", "description", "photo"}


async def get_product(product_id: int):
    async with async_session() as session:
        return await session.get(Product, product_id)


async def update_product(product_id: int, field: str, value):
    if field not in EDITABLE_FIELDS:
        raise ValueError(f"field {field!r} is not editable")
    async with async_session() as session:
        result = await session.execute(
            update(Product).where(Product.id == product_id).values({field: value})
        )
        await session.commit()
        return result.rowcount > 0


def _norm_col(col):
    c = func.replace(col, "ي", "ی", type_=String)
    c = func.replace(c, "ك", "ک", type_=String)
    return func.replace(c, "\u200c", "", type_=String)


async def search_products(query: str, limit: int = 10):
    words = normalize_fa(query).split()[:5]
    if not words:
        return []

    stmt = select(Product)
    for w in words:
        stmt = stmt.where(
            or_(
                _norm_col(Product.name).contains(w, autoescape=True),
                _norm_col(Product.description).contains(w, autoescape=True),
            )
        )

    async with async_session() as session:
        result = await session.scalars(stmt.order_by(Product.id).limit(limit))
        return list(result)