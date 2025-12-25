from aiogram import Router
from .start import router as start_router
from .search import router as search_router

# Создаем главный роутер пакета
router = Router()

# Подключаем дочерние роутеры
router.include_router(start_router)
router.include_router(search_router)
