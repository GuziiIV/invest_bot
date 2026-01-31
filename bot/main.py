import asyncio
from aiogram import Bot, Dispatcher
from aiogram.contrib.fsm_storage.memory import MemoryStorage

from config import config
from handlers import register_all_handlers

async def main():
    
    storage = MemoryStorage()
    bot = Bot(token=config['BOT_TOKEN'])
    dp = Dispatcher(bot, storage=storage)
    
    register_all_handlers(dp)
    
    try:
        print("Бот запущен!")
        await dp.start_polling(timeout=20)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())







import asyncio
from aiogram import Bot, Dispatcher
from aiogram.contrib.fsm_storage.memory import MemoryStorage

from bot.config import settings
from handlers import register_all_handlers

async def main():
    """Главная функция — ТОЛЬКО инициализация и запуск"""
    
    # Инициализация
    storage = MemoryStorage()
    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher(bot, storage=storage)
    
    # Регистрация handlers
    register_all_handlers(dp)
    
    # Запуск
    try:
        await dp.start_polling(timeout=20, skip_updates=True)
    finally:
        await bot.close_session()

if __name__ == "__main__":
    asyncio.run(main())
