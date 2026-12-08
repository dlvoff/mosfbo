from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from app.config import settings

session = AiohttpSession(proxy=settings.BOT_PROXY) if settings.BOT_PROXY else None
bot = Bot(token=settings.BOT_TOKEN, session=session)
dp = Dispatcher()