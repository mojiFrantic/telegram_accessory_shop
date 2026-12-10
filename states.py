from aiogram.fsm.state import State, StatesGroup

class ProductForm(StatesGroup):
    name = State()
    price = State()
    stock = State()
    description = State()
    photo = State()


class PaymentForm(StatesGroup):
    receipt = State()


class OrderForm(StatesGroup):
    name = State()
    phone = State()
    address = State()


class EditProduct(StatesGroup):
    value = State()
    photo = State()


class SearchForm(StatesGroup):
    query = State()