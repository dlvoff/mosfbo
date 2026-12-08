import os
import shutil
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton
)
from sqlalchemy import select, text

from app.database import AsyncSessionLocal
from app.models import User
from app.config import settings
from app.bot.i18n import t, btn_all

router = Router()


def is_allowed_to_debug(tg_id: int) -> bool:
    try:
        allowed_ids = [int(i.strip()) for i in settings.ALLOWED_DEBUG_IDS.split(",") if i.strip()]
    except Exception:
        allowed_ids = [settings.ADMIN_TG_ID]
    return tg_id in allowed_ids or tg_id == settings.ADMIN_TG_ID


def get_reply_keyboard(role: str, lang: str = "ru", tg_id: int = None) -> ReplyKeyboardMarkup:
    """Формирует постоянную нижнюю панель на выбранном языке пользователя."""
    debug_btn = KeyboardButton(text=t("btn_debug", lang))
    has_debug_access = tg_id and is_allowed_to_debug(tg_id)

    if role == "client":
        row2 = [KeyboardButton(text=t("btn_lang", lang))]
        if has_debug_access:
            row2.append(debug_btn)
        return ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text=t("btn_new_order", lang)), KeyboardButton(text=t("btn_my_orders", lang))],
                row2
            ],
            resize_keyboard=True
        )
    elif role == "loader":
        row2 = [KeyboardButton(text=t("btn_lang", lang))]
        if has_debug_access:
            row2.append(debug_btn)
        return ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text=t("btn_loader_tasks", lang))],
                row2
            ],
            resize_keyboard=True
        )
    elif role == "admin":
        row2 = [KeyboardButton(text=t("btn_lang", lang))]
        if has_debug_access:
            row2.append(debug_btn)
        return ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text=t("btn_admin_tasks", lang)), KeyboardButton(text=t("btn_create_invite", lang))],
                row2
            ],
            resize_keyboard=True
        )
    elif role == "driver":
        row2 = [KeyboardButton(text=t("btn_lang", lang))]
        if has_debug_access:
            row2.append(debug_btn)
        return ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text=t("btn_driver_tasks", lang))],
                row2
            ],
            resize_keyboard=True
        )
    
    fallback_row = [KeyboardButton(text="/start"), KeyboardButton(text=t("btn_lang", lang))]
    if has_debug_access:
        fallback_row.append(debug_btn)
    return ReplyKeyboardMarkup(
        keyboard=[fallback_row],
        resize_keyboard=True
    )


def get_debug_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    reset_labels = {
        "ru": "🗑 Сбросить все данные",
        "zh": "🗑 清空所有测试数据",
        "en": "🗑 Reset All Data"
    }
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"👨‍💼 {t('role_client', lang)}", callback_data="set_role_client"),
            InlineKeyboardButton(text=f"📦 {t('role_loader', lang)}", callback_data="set_role_loader"),
        ],
        [
            InlineKeyboardButton(text=f"👑 {t('role_admin', lang)}", callback_data="set_role_admin"),
            InlineKeyboardButton(text=f"🚚 {t('role_driver', lang)}", callback_data="set_role_driver"),
        ],
        [
            InlineKeyboardButton(text=reset_labels.get(lang, reset_labels["ru"]), callback_data="debug_reset_ask")
        ]
    ])


# --- 1. ПЕРЕКЛЮЧЕНИЕ ЯЗЫКА (ДОСТУПНО ВСЕМ ПОЛЬЗОВАТЕЛЯМ) ---
@router.message(Command("lang"))
@router.message(F.text.in_(btn_all("btn_lang")))
async def cmd_choose_language(message: Message):
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == message.from_user.id))
        user = res.scalar_one_or_none()
        lang = (user.lang if user and user.lang else "ru")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="set_lang_ru")],
        [InlineKeyboardButton(text="🇨🇳 中文 (简体)", callback_data="set_lang_zh")],
        [InlineKeyboardButton(text="🇬🇧 English", callback_data="set_lang_en")],
    ])
    await message.answer(t("choose_lang", lang), reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("set_lang_"))
async def process_language_switch(callback: CallbackQuery):
    new_lang = callback.data.split("_")[2]

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == callback.from_user.id))
        user = res.scalar_one_or_none()
        if not user:
            user = User(
                tg_id=callback.from_user.id,
                username=callback.from_user.username,
                role="pending",
                lang=new_lang
            )
            session.add(user)
        else:
            user.lang = new_lang
        await session.commit()
        current_role = user.role

    # Если пользователь еще не активировал инвайт, не пускаем в главное меню при смене языка
    if current_role == "pending":
        await callback.message.edit_text(t("lang_changed", new_lang), parse_mode="HTML")
        await callback.message.answer(t("invite_welcome", new_lang), parse_mode="HTML")
        await callback.answer()
        return

    reply_kb = get_reply_keyboard(current_role, new_lang, callback.from_user.id)
    role_name = t(f"role_{current_role}", new_lang)

    await callback.message.edit_text(t("lang_changed", new_lang), parse_mode="HTML")
    await callback.message.answer(
        t("welcome", new_lang, role=role_name),
        reply_markup=reply_kb,
        parse_mode="HTML"
    )
    await callback.answer()


# --- 2. ПАНЕЛЬ ОТЛАДКИ РОЛЕЙ (/debug) ---
@router.message(Command("debug"))
@router.message(F.text.in_(btn_all("btn_debug")))
async def cmd_debug(message: Message):
    if not is_allowed_to_debug(message.from_user.id):
        await message.answer("⛔ У вас нет доступа к панели отладки / Access denied.")
        return

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == message.from_user.id))
        user = res.scalar_one_or_none()
        current_role = user.role if user else "client"
        lang = (user.lang if user and user.lang else "ru")

    await message.answer(
        f"🛠 <b>Debug Panel</b>\n"
        f"Role: <code>{current_role}</code> | Lang: <code>{lang}</code>",
        reply_markup=get_debug_keyboard(lang),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("set_role_"))
async def process_role_switch(callback: CallbackQuery):
    if not is_allowed_to_debug(callback.from_user.id):
        await callback.answer("⛔ Нет доступа / Access denied", show_alert=True)
        return

    new_role = callback.data.split("_")[2]

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == callback.from_user.id))
        user = res.scalar_one_or_none()
        if not user:
            user = User(
                tg_id=callback.from_user.id,
                username=callback.from_user.username,
                role=new_role,
                lang="ru"
            )
            session.add(user)
        else:
            user.role = new_role
        await session.commit()
        lang = user.lang or "ru"

    role_name = t(f"role_{new_role}", lang)
    reply_kb = get_reply_keyboard(new_role, lang, callback.from_user.id)

    await callback.message.edit_text(
        f"✅ <b>{role_name}</b>",
        parse_mode="HTML"
    )
    await callback.message.answer(
        t("welcome", lang, role=role_name),
        reply_markup=reply_kb,
        parse_mode="HTML"
    )
    await callback.answer()


# --- 3. СБРОС ВСЕХ ДАННЫХ ---
@router.callback_query(F.data == "debug_reset_ask")
async def debug_reset_ask(callback: CallbackQuery):
    if not is_allowed_to_debug(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⚠️ Да, удалить всё! / Yes", callback_data="debug_reset_confirm"),
            InlineKeyboardButton(text="❌ Отмена / Cancel", callback_data="debug_reset_cancel")
        ]
    ])
    await callback.message.edit_text(
        "⚠️ <b>Вы уверены, что хотите сбросить все данные?</b>\n"
        "Будут удалены все заказы, коробки, PDF и фотографии, а счётчик заказов вернётся к <b>#1</b>.",
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "debug_reset_cancel")
async def debug_reset_cancel(callback: CallbackQuery):
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == callback.from_user.id))
        user = res.scalar_one_or_none()
        lang = (user.lang if user and user.lang else "ru")

    await callback.message.edit_text(
        "🛠 <b>Debug Panel</b>\nСброс данных отменён.",
        reply_markup=get_debug_keyboard(lang),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "debug_reset_confirm")
async def debug_reset_confirm(callback: CallbackQuery, state: FSMContext):
    if not is_allowed_to_debug(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        await session.execute(
            text("TRUNCATE TABLE orders, parcels, order_pdfs, media RESTART IDENTITY CASCADE;")
        )
        await session.commit()

    orders_dir = os.path.join(settings.UPLOAD_DIR, "orders")
    if os.path.exists(orders_dir):
        shutil.rmtree(orders_dir, ignore_errors=True)
    os.makedirs(orders_dir, exist_ok=True)

    await state.clear()

    await callback.message.edit_text(
        "🧹 <b>База данных и папка с файлами полностью очищены!</b>\n"
        "Новые заявки снова будут создаваться начиная с <b>Заказа #1</b>.",
        parse_mode="HTML"
    )
    await callback.answer("Данные успешно сброшены!")


@router.message(F.text.in_(btn_all("btn_create_invite")))
async def handle_create_invite_button(message: Message):
    from app.bot.handlers.workflow import cmd_create_invite
    await cmd_create_invite(message)
