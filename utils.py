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


def parse_int(text: str, min_value: int, max_value: int) -> int | None:
    text = to_english_digits(text).replace(",", "").strip()
    if not text.isdigit():
        return None
    n = int(text)
    return n if min_value <= n <= max_value else None


def normalize_fa(text: str) -> str:
    return (
        text.replace("ي", "ی")
        .replace("ك", "ک")
        .replace("\u200c", "")
        .strip()
        .lower()
    )