import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import settings
from app.database import engine, Base, init_db
from app.bot.bot_instance import bot, dp
from app.bot.handlers import debug, workflow
from app.web_admin import router as web_admin_router
from starlette.middleware.sessions import SessionMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Создаем таблицы и автоматически добавляем необходимые колонки
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS lang VARCHAR DEFAULT 'ru';"))
        await conn.execute(text("ALTER TABLE parcels ADD COLUMN IF NOT EXISTS is_packed BOOLEAN DEFAULT FALSE;"))

    dp.include_router(debug.router)
    dp.include_router(workflow.router)

    polling_task = asyncio.create_task(dp.start_polling(bot))
    yield
    polling_task.cancel()


app = FastAPI(title="MOSFBO System", lifespan=lifespan)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

app.include_router(web_admin_router)

# Подключаем SessionMiddleware
app.add_middleware(SessionMiddleware, secret_key="mosfbo-super-secret-session-key")