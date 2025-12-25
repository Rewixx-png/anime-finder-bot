from aiogram import Router
from aiogram.types import Message
from aiogram.filters import CommandStart

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "🤖 <b>Anime Finder v3.1 (Refactored)</b>\n\n"
        "Я обновлен и структурирован.\n"
        "Алгоритмы поиска:\n"
        "1. Проверка оригинала\n"
        "2. Усиление света (Equalization) для темных сцен\n"
        "3. Smart Crop для скриншотов с телефона\n\n"
        "Отправляй фото или видео!"
    )
