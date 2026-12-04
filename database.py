from sqlalchemy import ForeignKey, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

engine = create_async_engine("sqlite+aiosqlite:///shop.db")
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str]
    name: Mapped[str]
    price: Mapped[int]
    description: Mapped[str]
    photo: Mapped[str]


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(default=1)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_products():
    async with async_session() as session:
        if await session.scalar(select(Product).limit(1)):
            return  # قبلاً داده داریم
        session.add_all([
            Product(category="ring", name="انگشتر نقره نگین‌دار", price=450000,
                    description="نقره عیار ۹۲۵ با نگین فیروزه",
                    photo="https://newkhane.ir/wp-content/uploads/2022/01/111427849.jpg"),
            Product(category="ring", name="انگشتر استیل ساده", price=180000,
                    description="استیل ضدزنگ، مناسب استفاده روزانه",
                    photo="https://statics.basalam.com/public-182/users/zJ2D47/04-15/QCptSZN3ZuLFcfClVbBW3Sb9508Y3UgkLB85XXRH7q5Wi2BnhV.jpg_512X512X70.jpg"),
            Product(category="necklace", name="گردنبند قلب", price=320000,
                    description="زنجیر آبکاری طلا با آویز قلب",
                    photo="https://dkstatics-public.digikala.com/digikala-products/e4775ae8b3a8d674ced317828cef8f397479e972_1707655608.jpg?x-oss-process=image/resize,m_lfit,h_800,w_800/quality,q_90"),
            Product(category="bracelet", name="دستبند استیل کروم هارتس", price=1200000,
                    description="دست بند کروم هارتز لیمیتد ادیشن، جنس استیل رنگ ثابت",
                    photo="https://image.torob.com/base/images/3l/QG/3lQGPmVN0vtPPd2O.jpg_/280x280.jpg")        
        ])
        await session.commit()


async def get_products_by_category(category: str):
    async with async_session() as session:
        result = await session.scalars(
            select(Product).where(Product.category == category)
        )
        return list(result)


async def add_to_cart(user_id: int, product_id: int):
    async with async_session() as session:
        item = await session.scalar(
            select(CartItem).where(
                CartItem.user_id == user_id,
                CartItem.product_id == product_id,
            )
        )
        if item:
            item.quantity += 1
        else:
            session.add(CartItem(user_id=user_id, product_id=product_id))
        await session.commit()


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