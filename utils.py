from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message


def to_english_digits(text: str) -> str:
    return text.translate(
        str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    )


async def safe_delete(message: Message):
    try:
        await message.delete()
    except TelegramBadRequest:
        pass  # پیام خیلی قدیمیه یا قبلاً پاک شده؛ مهم نیست