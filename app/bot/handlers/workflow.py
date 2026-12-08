import asyncio
import os
import zipfile
import shutil
import secrets
from collections import defaultdict
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    FSInputFile
)
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from app.database import AsyncSessionLocal
from app.models import User, Order, Parcel, Media, OrderPdf, InviteCode
from app.services.parser_service import parse_excel_order, match_pdf_supply_id, merge_pdfs_by_supply
from app.config import settings
from app.bot.i18n import t, btn_all
from app.bot.handlers.debug import get_reply_keyboard

router = Router()

ORDER_LOCKS = defaultdict(asyncio.Lock)


class OrderFlow(StatesGroup):
    waiting_company = State()
    waiting_excel = State()
    waiting_pdf = State()
    waiting_loader_photos = State()
    waiting_driver_photos = State()
    waiting_invite_code = State()


def get_wizard_keyboard(lang: str = "ru", show_submit: bool = False) -> ReplyKeyboardMarkup:
    rows = []
    if show_submit:
        rows.append([KeyboardButton(text=t("btn_submit_order", lang))])
    rows.append([KeyboardButton(text=t("btn_cancel_order", lang))])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def get_photo_wizard_keyboard(lang: str = "ru") -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("btn_cancel_photos", lang))]],
        resize_keyboard=True
    )


def extract_zip_safe(archive_path: str, extract_to: str):
    os.makedirs(extract_to, exist_ok=True)
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            fname = info.filename
            if info.flag_bits & 0x800 == 0:
                try:
                    fname = fname.encode("cp437").decode("gbk")
                except Exception:
                    try:
                        fname = fname.encode("cp437").decode("utf-8", errors="ignore")
                    except Exception:
                        pass
            target_path = os.path.join(extract_to, fname.replace("/", os.sep))
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            with zf.open(info) as src, open(target_path, "wb") as dst:
                shutil.copyfileobj(src, dst)


async def parse_zip_order(archive_path: str, order_dir: str, lang: str = "ru") -> dict:
    temp_extract_dir = os.path.join(order_dir, "extracted_temp")
    excel_dir = os.path.join(order_dir, "excel")
    pdf_dir = os.path.join(order_dir, "pdfs")
    os.makedirs(excel_dir, exist_ok=True)
    os.makedirs(pdf_dir, exist_ok=True)

    extract_zip_safe(archive_path, temp_extract_dir)

    found_excels = []
    raw_found_pdfs = []

    for root, _, files in os.walk(temp_extract_dir):
        if "__MACOSX" in root or "eaDir" in root:
            continue
        for f in files:
            if f.startswith("~$") or f.startswith("."):
                continue
            full_p = os.path.join(root, f)
            low_f = f.lower()
            if low_f.endswith((".xls", ".xlsx")):
                found_excels.append(full_p)
            elif low_f.endswith(".pdf"):
                raw_found_pdfs.append(full_p)

    if not found_excels and not raw_found_pdfs:
        shutil.rmtree(temp_extract_dir, ignore_errors=True)
        raise ValueError(t("err_zip_no_excel", lang))

    all_parcels = []
    warehouses = []
    timeslots = []
    saved_excel_paths = []

    for idx, exc_path in enumerate(found_excels, 1):
        dest_name = f"zip_table_{idx}_{os.path.basename(exc_path)}"
        dest_exc = os.path.join(excel_dir, dest_name)
        shutil.copy2(exc_path, dest_exc)
        saved_excel_paths.append(dest_exc)

        parsed = await parse_excel_order(dest_exc)
        all_parcels.extend(parsed["parcels"])
        if parsed.get("warehouse") and parsed["warehouse"] not in warehouses:
            warehouses.append(parsed["warehouse"])
        if parsed.get("timeslot") and parsed["timeslot"] != "Не определено" and parsed["timeslot"] not in timeslots:
            timeslots.append(parsed["timeslot"])

    saved_pdfs = merge_pdfs_by_supply(raw_found_pdfs, pdf_dir, all_parcels)
    shutil.rmtree(temp_extract_dir, ignore_errors=True)

    return {
        "warehouse": " / ".join(warehouses) if warehouses else None,
        "timeslot": " / ".join(timeslots) if timeslots else None,
        "parcels": all_parcels,
        "excel_paths": saved_excel_paths,
        "pdfs": saved_pdfs,
    }


async def get_or_create_user(tg_user) -> tuple[User, bool]:
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == tg_user.id))
        user = res.scalar_one_or_none()
        if not user:
            res_any = await session.execute(select(User).limit(1))
            is_first_user = res_any.scalar_one_or_none() is None

            initial_role = "admin" if is_first_user else "pending"
            user = User(tg_id=tg_user.id, username=tg_user.username, role=initial_role, lang="ru")
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user, not is_first_user
        return user, False


def group_order_parcels(parcels):
    groups = defaultdict(list)
    for p in parcels:
        sup_id = p.supply_id if p.supply_id and p.supply_id != "GENERAL" else "GENERAL"
        groups[sup_id].append(p)
    return groups


async def notify_role_users(bot, role: str, text_ru: str, text_zh: str, text_en: str):
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.role == role))
        users = res.scalars().all()
    for u in users:
        msg_text = text_zh if u.lang == "zh" else (text_en if u.lang == "en" else text_ru)
        try:
            await bot.send_message(u.tg_id, msg_text, parse_mode="HTML")
        except Exception:
            pass


@router.message(Command("menu"))
@router.message(Command("start"))
async def cmd_start_menu(message: Message, state: FSMContext):
    await state.clear()
    user, is_new = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"

    if user.role == "pending" or is_new:
        await state.set_state(OrderFlow.waiting_invite_code)
        await message.answer(t("invite_welcome", lang), parse_mode="HTML")
        return

    kb = get_reply_keyboard(user.role, lang, message.from_user.id)
    role_name = t(f"role_{user.role}", lang)

    await message.answer(
        t("welcome", lang, role=role_name),
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.message(OrderFlow.waiting_invite_code)
async def process_invite_code(message: Message, state: FSMContext):
    code_str = message.text.strip().upper() if message.text else ""
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(InviteCode).where(InviteCode.code == code_str, InviteCode.is_used == False))
        invite = res.scalar_one_or_none()

        if not invite:
            await message.answer(t("invite_invalid", lang), parse_mode="HTML")
            return

        invite.is_used = True
        invite.used_by_tg_id = message.from_user.id

        res_user = await session.execute(select(User).where(User.tg_id == message.from_user.id))
        db_user = res_user.scalar_one()
        db_user.role = invite.role
        await session.commit()
        await session.refresh(db_user)

    await state.clear()
    kb = get_reply_keyboard(db_user.role, lang, message.from_user.id)
    role_name = t(f"role_{db_user.role}", lang)

    await message.answer(
        t("invite_success", lang, role=role_name) + t("welcome", lang, role=role_name),
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.message(F.text.in_(btn_all("btn_create_invite")))
@router.message(Command("invite"))
async def cmd_create_invite(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    if user.role != "admin":
        await message.answer(t("err_no_rights", lang))
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"👤 {t('role_client', lang)} (client)", callback_data="gen_invite_client")],
        [InlineKeyboardButton(text=f"📦 {t('role_loader', lang)} (loader)", callback_data="gen_invite_loader")],
        [InlineKeyboardButton(text=f"🚚 {t('role_driver', lang)} (driver)", callback_data="gen_invite_driver")],
        [InlineKeyboardButton(text=f"🛠 {t('role_admin', lang)} (admin)", callback_data="gen_invite_admin")],
    ])
    await message.answer(t("invite_panel_title", lang), reply_markup=kb, parse_mode="HTML")


@router.callback_query(F.data.startswith("gen_invite_"))
async def callback_generate_invite(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    if user.role != "admin":
        await callback.answer(t("err_no_rights", lang), show_alert=True)
        return

    target_role = callback.data.replace("gen_invite_", "")
    if target_role not in ["client", "loader", "driver", "admin"]:
        await callback.answer("⚠️ Invalid role", show_alert=True)
        return

    random_code = secrets.token_hex(4).upper()

    async with AsyncSessionLocal() as session:
        session.add(InviteCode(code=random_code, role=target_role))
        await session.commit()

    role_title = t(f"role_{target_role}", lang)

    await callback.message.edit_text(
        t("invite_created", lang, role_title=role_title, target_role=target_role, code=random_code),
        parse_mode="HTML"
    )
    await callback.answer("OK")


@router.message(F.text.in_(btn_all("btn_cancel_order")))
async def cancel_order_flow(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    data = await state.get_data()
    order_id = data.get("order_id")

    if order_id:
        async with AsyncSessionLocal() as session:
            order = await session.get(Order, order_id)
            if order and order.status == "NEW":
                await session.delete(order)
                await session.commit()

    await state.clear()
    kb = get_reply_keyboard(user.role, lang, message.from_user.id)
    await message.answer(
        t("order_cancelled", lang),
        reply_markup=kb,
        parse_mode="HTML"
    )


@router.message(F.text.in_(btn_all("btn_cancel_photos")))
async def cancel_photo_flow(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    await state.clear()
    kb = get_reply_keyboard(user.role, lang, message.from_user.id)
    await message.answer(
        t("photo_mode_cancelled", lang),
        reply_markup=kb,
        parse_mode="HTML"
    )


# =====================================================================
# 1. СЦЕНАРИЙ КЛИЕНТА
# =====================================================================
@router.message(F.text.in_(btn_all("btn_new_order")))
async def client_start_order(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    if user.role != "client":
        return
    lang = user.lang or "ru"

    if user.company_name:
        async with AsyncSessionLocal() as session:
            db_user = await session.get(User, user.id)
            new_order = Order(client_id=db_user.id, status="NEW")
            session.add(new_order)
            await session.commit()
            await state.update_data(order_id=new_order.id, summary_msg_id=None)

        await state.set_state(OrderFlow.waiting_excel)
        await message.answer(
            f"{t('using_existing_company', lang, company=user.company_name)}\n\n"
            f"{t('ask_excel_file', lang)}",
            reply_markup=get_wizard_keyboard(lang, show_submit=False),
            parse_mode="HTML"
        )
    else:
        await state.set_state(OrderFlow.waiting_company)
        await message.answer(
            t("ask_company", lang),
            reply_markup=get_wizard_keyboard(lang, show_submit=False),
            parse_mode="HTML"
        )


@router.message(OrderFlow.waiting_company)
async def client_set_company(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    if not message.text:
        await message.answer(t("ask_company", lang), parse_mode="HTML")
        return

    company_str = message.text.strip()
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.tg_id == message.from_user.id))
        db_user = res.scalar_one()
        db_user.company_name = company_str

        new_order = Order(client_id=db_user.id, status="NEW")
        session.add(new_order)
        await session.commit()
        await state.update_data(order_id=new_order.id, summary_msg_id=None)

    await state.set_state(OrderFlow.waiting_excel)
    await message.answer(
        t("company_saved_ask_excel", lang, company=company_str),
        reply_markup=get_wizard_keyboard(lang, show_submit=False),
        parse_mode="HTML"
    )


async def _Finalize_client_order(bot, chat_id: int, user: User, order_id: int, state: FSMContext, callback: CallbackQuery = None):
    lang = user.lang or "ru"
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order).options(selectinload(Order.parcels)).where(Order.id == order_id)
        )
        order = res.scalar_one_or_none()
        if not order or len(order.parcels) == 0:
            if callback:
                await callback.answer(t("err_need_excel_first", lang), show_alert=True)
            else:
                await bot.send_message(chat_id, t("err_need_excel_first", lang), parse_mode="HTML")
            return

        order.status = "WAIT_ADMIN_CHECK"
        await session.commit()

    await state.clear()
    kb = get_reply_keyboard(user.role, lang, user.tg_id)

    if callback:
        await callback.message.edit_text(
            t("order_sent_to_admin", lang, order_id=order_id),
            parse_mode="HTML"
        )
        await callback.message.answer(t("order_completed_toast", lang), reply_markup=kb)
        await callback.answer()
    else:
        await bot.send_message(
            chat_id,
            t("order_sent_to_admin", lang, order_id=order_id),
            reply_markup=kb,
            parse_mode="HTML"
        )


@router.message(OrderFlow.waiting_excel, F.text.in_(btn_all("btn_submit_order")))
@router.message(OrderFlow.waiting_pdf, F.text.in_(btn_all("btn_submit_order")))
async def client_finish_order_reply(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    data = await state.get_data()
    order_id = data.get("order_id")
    if order_id:
        await _Finalize_client_order(message.bot, message.chat.id, user, order_id, state)


@router.callback_query(F.data.startswith("finish_pdfs_"))
async def client_finish_order_inline(callback: CallbackQuery, state: FSMContext):
    user, _ = await get_or_create_user(callback.from_user)
    order_id = int(callback.data.split("_")[2])
    await _Finalize_client_order(callback.bot, callback.message.chat.id, user, order_id, state, callback=callback)


@router.message(OrderFlow.waiting_excel, F.document)
@router.message(OrderFlow.waiting_pdf, F.document)
async def client_upload_any_document(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    doc = message.document
    fname_low = doc.file_name.lower()

    is_excel = fname_low.endswith((".xlsx", ".xls"))
    is_pdf = fname_low.endswith(".pdf")
    is_zip = fname_low.endswith(".zip")

    if not (is_excel or is_pdf or is_zip):
        await message.answer(t("err_not_excel", lang), parse_mode="HTML")
        return

    data = await state.get_data()
    order_id = data.get("order_id")
    if not order_id:
        return

    order_dir = os.path.join(settings.UPLOAD_DIR, "orders", str(order_id))
    os.makedirs(order_dir, exist_ok=True)

    async with ORDER_LOCKS[order_id]:
        data = await state.get_data()
        summary_msg_id = data.get("summary_msg_id")

        if not summary_msg_id:
            wait_msg = await message.answer(t("wait_ai_excel", lang), parse_mode="HTML")
            summary_msg_id = wait_msg.message_id
            await state.update_data(summary_msg_id=summary_msg_id)

        try:
            if is_excel:
                excel_dir = os.path.join(order_dir, "excel")
                os.makedirs(excel_dir, exist_ok=True)
                file_path = os.path.join(excel_dir, doc.file_name)
                await message.bot.download(doc, destination=file_path)

                parsed = await parse_excel_order(file_path)
                new_excel_paths = [file_path]
                new_parcels = parsed["parcels"]
                new_warehouse = parsed.get("warehouse")
                new_timeslot = parsed.get("timeslot")
                new_pdfs = []

            elif is_pdf:
                pdf_dir = os.path.join(order_dir, "pdfs")
                os.makedirs(pdf_dir, exist_ok=True)
                file_path = os.path.join(pdf_dir, doc.file_name)
                await message.bot.download(doc, destination=file_path)

                new_excel_paths = []
                new_parcels = []
                new_warehouse = None
                new_timeslot = None
                new_pdfs = [{"supply_id": "GENERAL", "file_path": file_path}]

            else:
                archive_path = os.path.join(order_dir, doc.file_name)
                await message.bot.download(doc, destination=archive_path)

                parsed = await parse_zip_order(archive_path, order_dir, lang=lang)
                new_excel_paths = parsed["excel_paths"]
                new_parcels = parsed["parcels"]
                new_warehouse = parsed.get("warehouse")
                new_timeslot = parsed.get("timeslot")
                new_pdfs = parsed["pdfs"]

            async with AsyncSessionLocal() as session:
                res = await session.execute(
                    select(Order)
                    .options(selectinload(Order.parcels), selectinload(Order.pdf_files))
                    .where(Order.id == order_id)
                )
                order = res.scalar_one()

                if new_excel_paths:
                    existing_paths = order.excel_path.split("|") if order.excel_path else []
                    for p in new_excel_paths:
                        if p not in existing_paths:
                            existing_paths.append(p)
                    order.excel_path = "|".join(existing_paths)

                if new_warehouse:
                    order.warehouse = new_warehouse
                if new_timeslot and new_timeslot != "Не определено":
                    order.timeslot = new_timeslot

                for p in new_parcels:
                    session.add(Parcel(
                        order_id=order.id,
                        supply_id=p["supply_id"],
                        box_barcode=p["box_barcode"],
                        sku=p["sku"],
                        quantity=p["quantity"]
                    ))
                await session.flush()

                res_all_p = await session.execute(select(Parcel).where(Parcel.order_id == order_id))
                all_order_parcels = [
                    {"supply_id": item.supply_id, "box_barcode": item.box_barcode}
                    for item in res_all_p.scalars().all()
                ]

                if new_parcels and all_order_parcels:
                    res_existing_pdfs = await session.execute(select(OrderPdf).where(OrderPdf.order_id == order_id))
                    for existing_pdf in res_existing_pdfs.scalars().all():
                        if existing_pdf.supply_id == "GENERAL":
                            matched = match_pdf_supply_id(existing_pdf.file_path, all_order_parcels)
                            if matched != "GENERAL":
                                existing_pdf.supply_id = matched

                for pdf_item in new_pdfs:
                    sup_id = pdf_item["supply_id"]
                    if sup_id == "GENERAL" and all_order_parcels:
                        sup_id = match_pdf_supply_id(pdf_item["file_path"], all_order_parcels)
                    session.add(OrderPdf(
                        order_id=order.id,
                        supply_id=sup_id,
                        file_path=pdf_item["file_path"]
                    ))

                await session.commit()

                res_final = await session.execute(
                    select(Order)
                    .options(selectinload(Order.parcels), selectinload(Order.pdf_files))
                    .where(Order.id == order_id)
                )
                final_order = res_final.scalar_one()

            await state.set_state(OrderFlow.waiting_pdf)
            
            has_parcels = len(final_order.parcels) > 0
            await message.answer("📁", reply_markup=get_wizard_keyboard(lang, show_submit=has_parcels))

            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=t("btn_finish_pdfs", lang), callback_data=f"finish_pdfs_{order_id}")]
            ])

            summary_str = t(
                "excel_parsed_ask_pdf",
                lang,
                order_id=order_id,
                warehouse=final_order.warehouse or "—",
                timeslot=final_order.timeslot or "—"
            )

            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=summary_msg_id,
                    text=summary_str,
                    reply_markup=kb,
                    parse_mode="HTML"
                )
            except Exception:
                pass

        except Exception as e:
            await message.answer(f"❌ {e}", parse_mode="HTML")


@router.message(F.text.in_(btn_all("btn_my_orders")))
async def client_orders_list(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    if user.role != "client":
        return
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files))
            .where(Order.client_id == user.id, Order.status.notin_(["DELIVERED", "REJECTED", "NEW"]))
            .order_by(Order.id.desc())
        )
        orders = res.scalars().all()

    if not orders:
        await message.answer(t("no_client_orders", lang), parse_mode="HTML")
        return

    kb_buttons = []
    for o in orders:
        kb_buttons.append([InlineKeyboardButton(text=f"📋 Заказ #{o.id} | {o.warehouse or 'Склад'} ({o.status})", callback_data=f"client_order_view_{o.id}")])

    if lang == "zh":
        title_text = "📋 <b>您的入仓单：</b> 请选择以查看详情："
    elif lang == "en":
        title_text = "📋 <b>Your Orders:</b> Select to view details:"
    else:
        title_text = "📋 <b>Ваши заявки:</b> Выберите для просмотра деталей:"

    await message.answer(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")


@router.callback_query(F.data.startswith("client_order_view_"))
async def client_order_detail_view(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files))
            .where(Order.id == order_id, Order.client_id == user.id)
        )
        o = res.scalar_one_or_none()

    if not o:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    if lang == "zh":
        text = (
            f"📋 <b>订单 #{o.id} 详情</b>\n"
            f"📊 状态: <code>{o.status}</code>\n"
            f"📍 仓库: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 时间段: <b>{o.timeslot or '—'}</b>\n"
            f"📦 总箱数: <b>{len(o.parcels)}</b>"
        )
        back_btn = "🔙 返回列表"
    elif lang == "en":
        text = (
            f"📋 <b>Order #{o.id} Details</b>\n"
            f"📊 Status: <code>{o.status}</code>\n"
            f"📍 Warehouse: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 Timeslot: <b>{o.timeslot or '—'}</b>\n"
            f"📦 Boxes: <b>{len(o.parcels)}</b>"
        )
        back_btn = "🔙 Back to List"
    else:
        text = (
            f"📋 <b>Детали заказа #{o.id}</b>\n"
            f"📊 Статус: <code>{o.status}</code>\n"
            f"📍 Склад: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 Таймслот: <b>{o.timeslot or '—'}</b>\n"
            f"📦 Коробок: <b>{len(o.parcels)}</b>"
        )
        back_btn = "🔙 Назад к списку"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=back_btn, callback_data="client_back_to_list")]
    ])
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "client_back_to_list")
async def client_back_to_list(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files))
            .where(Order.client_id == user.id, Order.status.notin_(["DELIVERED", "REJECTED", "NEW"]))
            .order_by(Order.id.desc())
        )
        orders = res.scalars().all()

    if not orders:
        await callback.message.edit_text(t("no_client_orders", lang))
        await callback.answer()
        return

    kb_buttons = []
    for o in orders:
        kb_buttons.append([InlineKeyboardButton(text=f"📋 Заказ #{o.id} | {o.warehouse or 'Склад'} ({o.status})", callback_data=f"client_order_view_{o.id}")])

    if lang == "zh":
        title_text = "📋 <b>您的入仓单：</b> 请选择以查看详情："
    elif lang == "en":
        title_text = "📋 <b>Your Orders:</b> Select to view details:"
    else:
        title_text = "📋 <b>Ваши заявки:</b> Выберите для просмотра деталей:"

    await callback.message.edit_text(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")
    await callback.answer()


# =====================================================================
# 2. СЦЕНАРИЙ ГРУЗЧИКА
# =====================================================================
@router.message(F.text.in_(btn_all("btn_loader_tasks")))
async def loader_show_tasks(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    if user.role != "loader":
        return
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files), selectinload(Order.client))
            .where(Order.status == "READY_FOR_PACKING")
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await message.answer(t("no_loader_tasks", lang), parse_mode="HTML")
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        kb_buttons.append([InlineKeyboardButton(
            text=f"📦 #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'} ({len(o.parcels)} кор.)",
            callback_data=f"loader_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "📦 <b>待打包任务（按紧急程度排序）：</b>\n请选择订单查看详情："
    elif lang == "en":
        title_text = "📦 <b>Packing Tasks (by urgency):</b>\nSelect order to view details:"
    else:
        title_text = "📦 <b>Задачи на сборку (по срочности):</b>\nВыберите заказ для просмотра деталей:"

    await message.answer(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")


@router.callback_query(F.data.startswith("loader_task_view_"))
async def loader_task_detail_view(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files), selectinload(Order.client))
            .where(Order.id == order_id)
        )
        o = res.scalar_one_or_none()

    if not o:
        await callback.answer("Задача не найдена", show_alert=True)
        return

    groups = group_order_parcels(o.parcels)
    company = o.client.company_name if o.client and o.client.company_name else "—"

    header_text = t(
        "loader_task_header",
        lang,
        order_id=o.id,
        company=company,
        warehouse=o.warehouse or "—",
        timeslot=o.timeslot or "—",
        groups=len(groups),
        boxes=len(o.parcels)
    )

    if lang == "zh":
        b_pdf = f"📄 下载所有 PDF 箱唛 ({len(o.pdf_files)})"
        b_excel = "📊 下载 Excel 计划表"
        b_back = "🔙 返回任务列表"
    elif lang == "en":
        b_pdf = f"📄 Download all PDF labels ({len(o.pdf_files)})"
        b_excel = "📊 Download Excel plan"
        b_back = "🔙 Back to task list"
    else:
        b_pdf = f"📄 Скачать все этикетки PDF ({len(o.pdf_files)})"
        b_excel = "📊 Скачать Excel-план"
        b_back = "🔙 К списку задач"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=b_pdf, callback_data=f"loader_dl_pdfs_{o.id}")],
        [InlineKeyboardButton(text=b_excel, callback_data=f"loader_dl_excel_{o.id}")],
        [InlineKeyboardButton(text=t("btn_start_pack_photos", lang, order_id=o.id), callback_data=f"pack_start_photos_{o.id}")],
        [InlineKeyboardButton(text=b_back, callback_data="loader_back_to_list")]
    ])
    await callback.message.edit_text(header_text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("loader_dl_pdfs_"))
async def loader_download_pdfs(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(OrderPdf).where(OrderPdf.order_id == order_id))
        pdfs = res.scalars().all()
        if not pdfs:
            await callback.answer("PDF этикетки не найдены", show_alert=True)
            return
        for pdf in pdfs:
            if pdf.file_path and os.path.exists(pdf.file_path):
                await callback.message.answer_document(FSInputFile(pdf.file_path), caption=f"🏷 PDF Label (Supply ID: {pdf.supply_id})")
    await callback.answer()


@router.callback_query(F.data.startswith("loader_dl_excel_"))
async def loader_download_excel(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order and order.excel_path:
            for p in order.excel_path.split("|"):
                if os.path.exists(p):
                    await callback.message.answer_document(FSInputFile(p), caption=f"📊 Excel Plan (Order #{order_id})")
    await callback.answer()


@router.callback_query(F.data == "loader_back_to_list")
async def loader_back_to_list(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.pdf_files), selectinload(Order.client))
            .where(Order.status == "READY_FOR_PACKING")
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await callback.message.edit_text(t("no_loader_tasks", lang), parse_mode="HTML")
        await callback.answer()
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        kb_buttons.append([InlineKeyboardButton(
            text=f"📦 #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'} ({len(o.parcels)} кор.)",
            callback_data=f"loader_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "📦 <b>待打包任务（按紧急程度排序）：</b>\n请选择订单查看详情："
    elif lang == "en":
        title_text = "📦 <b>Packing Tasks (by urgency):</b>\nSelect order to view details:"
    else:
        title_text = "📦 <b>Задачи на сборку (по срочности):</b>\nВыберите заказ для просмотра деталей:"

    await callback.message.edit_text(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("pack_start_photos_"))
async def loader_start_photos(callback: CallbackQuery, state: FSMContext):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    await state.update_data(order_id=order_id, photo_count=0)
    await state.set_state(OrderFlow.waiting_loader_photos)

    await callback.message.answer("📸", reply_markup=get_photo_wizard_keyboard(lang))
    msg = await callback.message.answer(
        t("loader_photo_status", lang, order_id=order_id, count=0),
        parse_mode="HTML"
    )
    await state.update_data(control_msg_id=msg.message_id)
    await callback.answer()


@router.message(OrderFlow.waiting_loader_photos, F.photo)
async def loader_receive_photo(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    data = await state.get_data()
    order_id = data.get("order_id")
    control_msg_id = data.get("control_msg_id")
    if not order_id:
        return

    photo = message.photo[-1]
    packing_dir = os.path.join(settings.UPLOAD_DIR, "orders", str(order_id), "photos", "packing")
    os.makedirs(packing_dir, exist_ok=True)
    file_path = os.path.join(packing_dir, f"packed_{photo.file_unique_id}.jpg")
    await message.bot.download(photo, destination=file_path)

    async with ORDER_LOCKS[order_id]:
        async with AsyncSessionLocal() as session:
            session.add(Media(order_id=order_id, uploaded_by=user.id, file_path=file_path, media_type="packing_photo"))
            await session.commit()

            res = await session.execute(
                select(Media).where(Media.order_id == order_id, Media.media_type == "packing_photo")
            )
            count = len(res.scalars().all())

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_finish_photos", lang), callback_data=f"pack_finish_photos_{order_id}")]
        ])

        if control_msg_id:
            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=control_msg_id,
                    text=t("loader_photo_status", lang, order_id=order_id, count=count),
                    reply_markup=kb,
                    parse_mode="HTML"
                )
            except Exception:
                pass


@router.message(OrderFlow.waiting_loader_photos)
async def loader_waiting_photos_fallback(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    await message.answer(t("err_expected_photo", lang), parse_mode="HTML")


@router.callback_query(F.data.startswith("pack_finish_photos_"))
async def loader_finish_photos(callback: CallbackQuery, state: FSMContext):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res_m = await session.execute(
            select(Media).where(Media.order_id == order_id, Media.media_type == "packing_photo")
        )
        if not res_m.scalars().all():
            await callback.answer(t("err_no_photos_uploaded", lang), show_alert=True)
            return

        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "WAIT_PACKING_APPROVAL"
            await session.commit()

    await state.clear()
    kb = get_reply_keyboard(user.role, lang, user.tg_id)
    await callback.message.edit_text(
        t("photos_sent_to_admin", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await callback.message.answer("✅", reply_markup=kb)
    await callback.answer()


# =====================================================================
# 3. СЦЕНАРИЙ ВОДИТЕЛЯ
# =====================================================================
@router.message(F.text.in_(btn_all("btn_driver_tasks")))
async def driver_show_tasks(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    if user.role != "driver":
        return
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.client))
            .where(Order.status.in_(["DISPATCHED", "IN_TRANSIT"]))
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await message.answer(t("no_driver_tasks", lang), parse_mode="HTML")
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        kb_buttons.append([InlineKeyboardButton(
            text=f"🚚 #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'}",
            callback_data=f"driver_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "🚚 <b>运输任务（按紧急程度排序）：</b>"
    elif lang == "en":
        title_text = "🚚 <b>Trips in Progress (by urgency):</b>"
    else:
        title_text = "🚚 <b>Рейсы в работу (по срочности):</b>"

    await message.answer(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")


@router.callback_query(F.data.startswith("driver_task_view_"))
async def driver_task_detail_view(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.client))
            .where(Order.id == order_id)
        )
        o = res.scalar_one_or_none()

    if not o:
        await callback.answer("Рейс не найден", show_alert=True)
        return

    company = o.client.company_name if o.client and o.client.company_name else "—"

    if lang == "zh":
        card_text = (
            f"🚚 <b>订单 #{o.id}</b> | 状态: <code>{o.status}</code>\n"
            f"🏢 客户: {company}\n"
            f"📍 仓库: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 预约时间: <b>{o.timeslot or '—'}</b>\n"
            f"📦 总箱数: <b>{len(o.parcels)}</b>"
        )
        b_back = "🔙 返回运输列表"
    elif lang == "en":
        card_text = (
            f"🚚 <b>Order #{o.id}</b> | Status: <code>{o.status}</code>\n"
            f"🏢 Client: {company}\n"
            f"📍 Warehouse: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 Timeslot: <b>{o.timeslot or '—'}</b>\n"
            f"📦 Boxes: <b>{len(o.parcels)}</b>"
        )
        b_back = "🔙 Back to trip list"
    else:
        card_text = (
            f"🚚 <b>Заказ #{o.id}</b> | Статус: <code>{o.status}</code>\n"
            f"🏢 Клиент: {company}\n"
            f"📍 Склад: <b>{o.warehouse or '—'}</b>\n"
            f"🕒 Таймслот: <b>{o.timeslot or '—'}</b>\n"
            f"📦 Коробок: <b>{len(o.parcels)}</b>"
        )
        b_back = "🔙 К списку рейсов"

    if o.status == "DISPATCHED":
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_driver_start", lang), callback_data=f"driver_start_{o.id}")],
            [InlineKeyboardButton(text=b_back, callback_data="driver_back_to_list")]
        ])
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_driver_photos", lang), callback_data=f"driver_start_photos_{o.id}")],
            [InlineKeyboardButton(text=b_back, callback_data="driver_back_to_list")]
        ])

    await callback.message.edit_text(card_text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "driver_back_to_list")
async def driver_back_to_list(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(selectinload(Order.parcels), selectinload(Order.client))
            .where(Order.status.in_(["DISPATCHED", "IN_TRANSIT"]))
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await callback.message.edit_text(t("no_driver_tasks", lang), parse_mode="HTML")
        await callback.answer()
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        kb_buttons.append([InlineKeyboardButton(
            text=f"🚚 #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'}",
            callback_data=f"driver_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "🚚 <b>运输任务（按紧急程度排序）：</b>"
    elif lang == "en":
        title_text = "🚚 <b>Trips in Progress (by urgency):</b>"
    else:
        title_text = "🚚 <b>Рейсы в работу (по срочности):</b>"

    await callback.message.edit_text(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("driver_start_"))
async def driver_handle_callbacks(callback: CallbackQuery, state: FSMContext):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"

    if callback.data.startswith("driver_start_photos_"):
        order_id = int(callback.data.split("_")[3])
        await state.update_data(order_id=order_id)
        await state.set_state(OrderFlow.waiting_driver_photos)

        await callback.message.answer("📸", reply_markup=get_photo_wizard_keyboard(lang))
        msg = await callback.message.answer(
            t("driver_photo_status", lang, order_id=order_id, count=0),
            parse_mode="HTML"
        )
        await state.update_data(control_msg_id=msg.message_id)
        await callback.answer()
        return

    order_id = int(callback.data.split("_")[2])
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one()
        order.status = "IN_TRANSIT"
        await session.commit()

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("btn_driver_photos", lang), callback_data=f"driver_start_photos_{order_id}")]
    ])
    await callback.message.edit_text(
        t("driver_in_transit", lang, order_id=order_id),
        reply_markup=kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(OrderFlow.waiting_driver_photos, F.photo)
async def driver_receive_photo(message: Message, state: FSMContext):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    data = await state.get_data()
    order_id = data.get("order_id")
    control_msg_id = data.get("control_msg_id")
    if not order_id:
        return

    photo = message.photo[-1]
    delivery_dir = os.path.join(settings.UPLOAD_DIR, "orders", str(order_id), "photos", "delivery")
    os.makedirs(delivery_dir, exist_ok=True)
    file_path = os.path.join(delivery_dir, f"delivered_{photo.file_unique_id}.jpg")
    await message.bot.download(photo, destination=file_path)

    async with ORDER_LOCKS[order_id]:
        async with AsyncSessionLocal() as session:
            session.add(Media(order_id=order_id, uploaded_by=user.id, file_path=file_path, media_type="delivery_photo"))
            await session.commit()

            res = await session.execute(
                select(Media).where(Media.order_id == order_id, Media.media_type == "delivery_photo")
            )
            count = len(res.scalars().all())

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_finish_photos", lang), callback_data=f"driver_finish_photos_{order_id}")]
        ])

        if control_msg_id:
            try:
                await message.bot.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=control_msg_id,
                    text=t("driver_photo_status", lang, order_id=order_id, count=count),
                    reply_markup=kb,
                    parse_mode="HTML"
                )
            except Exception:
                pass


@router.message(OrderFlow.waiting_driver_photos)
async def driver_waiting_photos_fallback(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    lang = user.lang or "ru"
    await message.answer(t("err_expected_photo", lang), parse_mode="HTML")


@router.callback_query(F.data.startswith("driver_finish_photos_"))
async def driver_finish_photos(callback: CallbackQuery, state: FSMContext):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res_m = await session.execute(
            select(Media).where(Media.order_id == order_id, Media.media_type == "delivery_photo")
        )
        if not res_m.scalars().all():
            await callback.answer(t("err_no_photos_uploaded", lang), show_alert=True)
            return

        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "WAIT_DELIVERY_APPROVAL"
            await session.commit()

    await state.clear()
    kb = get_reply_keyboard(user.role, lang, user.tg_id)
    await callback.message.edit_text(
        t("photos_sent_to_admin", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await callback.message.answer("✅", reply_markup=kb)
    await callback.answer()


# =====================================================================
# 4. СЦЕНАРИЙ АДМИНИСТРАТОРА
# =====================================================================
@router.message(F.text.in_(btn_all("btn_admin_tasks")))
async def admin_review_tasks(message: Message):
    user, _ = await get_or_create_user(message.from_user)
    if user.role != "admin":
        return
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(
                selectinload(Order.parcels),
                selectinload(Order.media),
                selectinload(Order.pdf_files),
                selectinload(Order.client)
            )
            .where(Order.status.in_(["WAIT_ADMIN_CHECK", "WAIT_PACKING_APPROVAL", "WAIT_DELIVERY_APPROVAL"]))
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await message.answer(t("no_admin_tasks", lang), parse_mode="HTML")
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        stage_label = "🔍 Проверка" if o.status == "WAIT_ADMIN_CHECK" else ("📦 Сборка" if o.status == "WAIT_PACKING_APPROVAL" else "🚚 Доставка")
        kb_buttons.append([InlineKeyboardButton(
            text=f"{stage_label} #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'}",
            callback_data=f"admin_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "📊 <b>待审核任务（按紧急程度排序）：</b>"
    elif lang == "en":
        title_text = "📊 <b>Tasks for Review (by urgency):</b>"
    else:
        title_text = "📊 <b>Задачи на проверку (по срочности):</b>"

    await message.answer(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")


@router.callback_query(F.data.startswith("admin_task_view_"))
async def admin_task_detail_view(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(
                selectinload(Order.parcels),
                selectinload(Order.media),
                selectinload(Order.pdf_files),
                selectinload(Order.client)
            )
            .where(Order.id == order_id)
        )
        o = res.scalar_one_or_none()

    if not o:
        await callback.answer("Задача не найдена", show_alert=True)
        return

    groups = group_order_parcels(o.parcels)
    company = o.client.company_name if o.client and o.client.company_name else "—"
    groups_summary = "\n".join([
        t("supply_group_bullet", lang, supply_id=sup_id, count=len(p_list))
        for sup_id, p_list in groups.items()
    ])

    if lang == "zh":
        b_excel = "📊 下载 Excel 计划表"
        b_pdf = f"📄 下载合并 PDF ({len(o.pdf_files)})"
        b_back = "🔙 返回任务列表"
        b_pack_photos = f"📸 查看打包照片 ({len(o.media) if o.media else 0}张)"
        b_deliv_photos = f"📸 查看送达照片 ({len(o.media) if o.media else 0}张)"
    elif lang == "en":
        b_excel = "📊 Download Excel plan"
        b_pdf = f"📄 Download merged PDFs ({len(o.pdf_files)})"
        b_back = "🔙 Back to task list"
        b_pack_photos = f"📸 View packing photos ({len(o.media) if o.media else 0})"
        b_deliv_photos = f"📸 View delivery photos ({len(o.media) if o.media else 0})"
    else:
        b_excel = "📊 Скачать Excel-план"
        b_pdf = f"🏷 Скачать объединенные PDF ({len(o.pdf_files)})"
        b_back = "🔙 К списку задач"
        b_pack_photos = f"📸 Посмотреть фото сборки ({len(o.media)} шт.)"
        b_deliv_photos = f"📸 Посмотреть фото доставки ({len(o.media)} шт.)"

    if o.status == "WAIT_ADMIN_CHECK":
        kb_buttons = [
            [InlineKeyboardButton(text=t("btn_adm_ok_new", lang), callback_data=f"adm_ok_new_{o.id}")],
            [InlineKeyboardButton(text=t("btn_adm_bad_new", lang), callback_data=f"adm_bad_new_{o.id}")]
        ]
        if o.excel_path:
            kb_buttons.append([InlineKeyboardButton(text=b_excel, callback_data=f"adm_dl_excel_{o.id}")])
        if o.pdf_files:
            kb_buttons.append([InlineKeyboardButton(text=b_pdf, callback_data=f"adm_dl_pdfs_{o.id}")])
        kb_buttons.append([InlineKeyboardButton(text=b_back, callback_data="admin_back_to_list")])

        kb = InlineKeyboardMarkup(inline_keyboard=kb_buttons)
        card_text = t(
            "admin_card_check",
            lang,
            stage=t("admin_stage_check", lang),
            order_id=o.id,
            company=company,
            warehouse=o.warehouse or "—",
            timeslot=o.timeslot or "—",
            boxes=len(o.parcels),
            pdfs=len(o.pdf_files),
            groups_summary=groups_summary
        )

    elif o.status == "WAIT_PACKING_APPROVAL":
        packing_photos = [m for m in o.media if m.media_type == "packing_photo"]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_adm_ok_pack", lang), callback_data=f"adm_ok_pack_{o.id}")],
            [InlineKeyboardButton(text=t("btn_adm_bad_pack", lang), callback_data=f"adm_bad_pack_{o.id}")],
            [InlineKeyboardButton(text=b_pack_photos, callback_data=f"adm_dl_pack_{o.id}")],
            [InlineKeyboardButton(text=b_back, callback_data="admin_back_to_list")]
        ])
        card_text = t(
            "admin_card_photos",
            lang,
            stage=t("admin_stage_pack", lang),
            order_id=o.id,
            company=company,
            warehouse=o.warehouse or "—",
            timeslot=o.timeslot or "—",
            photos_count=len(packing_photos)
        )

    else:
        delivery_photos = [m for m in o.media if m.media_type == "delivery_photo"]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t("btn_adm_ok_deliv", lang), callback_data=f"adm_ok_deliv_{o.id}")],
            [InlineKeyboardButton(text=t("btn_adm_bad_deliv", lang), callback_data=f"adm_bad_deliv_{o.id}")],
            [InlineKeyboardButton(text=b_deliv_photos, callback_data=f"adm_dl_deliv_{o.id}")],
            [InlineKeyboardButton(text=b_back, callback_data="admin_back_to_list")]
        ])
        card_text = t(
            "admin_card_photos",
            lang,
            stage=t("admin_stage_deliv", lang),
            order_id=o.id,
            company=company,
            warehouse=o.warehouse or "—",
            timeslot=o.timeslot or "—",
            photos_count=len(delivery_photos)
        )

    await callback.message.edit_text(card_text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "admin_back_to_list")
async def admin_back_to_list(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(
                selectinload(Order.parcels),
                selectinload(Order.media),
                selectinload(Order.pdf_files),
                selectinload(Order.client)
            )
            .where(Order.status.in_(["WAIT_ADMIN_CHECK", "WAIT_PACKING_APPROVAL", "WAIT_DELIVERY_APPROVAL"]))
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        orders = res.scalars().all()

    if not orders:
        await callback.message.edit_text(t("no_admin_tasks", lang), parse_mode="HTML")
        await callback.answer()
        return

    kb_buttons = []
    for o in orders:
        company = o.client.company_name if o.client and o.client.company_name else "Клиент"
        stage_label = "🔍 Проверка" if o.status == "WAIT_ADMIN_CHECK" else ("📦 Сборка" if o.status == "WAIT_PACKING_APPROVAL" else "🚚 Доставка")
        kb_buttons.append([InlineKeyboardButton(
            text=f"{stage_label} #{o.id} | {company} | 🕒 {o.timeslot or 'Срочно'}",
            callback_data=f"admin_task_view_{o.id}"
        )])

    if lang == "zh":
        title_text = "📊 <b>待审核任务（按紧急程度排序）：</b>"
    elif lang == "en":
        title_text = "📊 <b>Tasks for Review (by urgency):</b>"
    else:
        title_text = "📊 <b>Задачи на проверку (по срочности):</b>"

    await callback.message.edit_text(title_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_dl_excel_"))
async def admin_download_excel(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order and order.excel_path:
            for p in order.excel_path.split("|"):
                if os.path.exists(p):
                    await callback.message.answer_document(FSInputFile(p), caption=f"📊 Excel (Order #{order_id})")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_dl_pdfs_"))
async def admin_download_pdfs(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(OrderPdf).where(OrderPdf.order_id == order_id))
        pdfs = res.scalars().all()
        for pdf in pdfs:
            if pdf.file_path and os.path.exists(pdf.file_path):
                await callback.message.answer_document(FSInputFile(pdf.file_path), caption=f"🏷 PDF Label (Supply ID: {pdf.supply_id})")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_dl_pack_"))
async def admin_download_pack_photos(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Media).where(Media.order_id == order_id, Media.media_type == "packing_photo"))
        photos = res.scalars().all()
        for m in photos:
            if os.path.exists(m.file_path):
                await callback.message.answer_photo(FSInputFile(m.file_path), caption=f"📦 Packing Photo (Order #{order_id})")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_dl_deliv_"))
async def admin_download_deliv_photos(callback: CallbackQuery):
    order_id = int(callback.data.split("_")[3])
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Media).where(Media.order_id == order_id, Media.media_type == "delivery_photo"))
        photos = res.scalars().all()
        for m in photos:
            if os.path.exists(m.file_path):
                await callback.message.answer_photo(FSInputFile(m.file_path), caption=f"🚚 Delivery Photo (Order #{order_id})")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_ok_new_"))
async def admin_approve_new_order(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "READY_FOR_PACKING"
            await session.commit()

    await callback.message.edit_text(
        t("adm_msg_approved_new", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await notify_role_users(
        callback.bot,
        "loader",
        f"🔔 <b>Новая задача на сборку: Заказ #{order_id}!</b> Откройте «📦 Задачи на сборку».",
        f"🔔 <b>新打包任务：订单 #{order_id}！</b>请点击下方“📦 待打包任务”查看.",
        f"🔔 <b>New packing task: Order #{order_id}!</b> Check your Packing Tasks."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_bad_new_"))
async def admin_reject_new_order(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "REJECTED"
            await session.commit()

    await callback.message.edit_text(
        t("adm_msg_rejected_new", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_ok_pack_"))
async def admin_approve_packing(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "DISPATCHED"
            await session.commit()

    await callback.message.edit_text(
        t("adm_msg_approved_pack", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await notify_role_users(
        callback.bot,
        "driver",
        f"🔔 <b>Новый рейс готов к погрузке: Заказ #{order_id}!</b>",
        f"🔔 <b>新运输任务待发运：订单 #{order_id}！</b>",
        f"🔔 <b>New trip ready for dispatch: Order #{order_id}!</b>"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_bad_pack_"))
async def admin_reject_packing_photos(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res_m = await session.execute(
            select(Media).where(Media.order_id == order_id, Media.media_type == "packing_photo")
        )
        for m in res_m.scalars().all():
            if os.path.exists(m.file_path):
                try:
                    os.remove(m.file_path)
                except Exception:
                    pass
        await session.execute(
            delete(Media).where(Media.order_id == order_id, Media.media_type == "packing_photo")
        )

        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "READY_FOR_PACKING"
        await session.commit()

    await callback.message.edit_text(
        t("adm_msg_rejected_pack", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await notify_role_users(
        callback.bot,
        "loader",
        f"⚠️ <b>Администратор отклонил фото сборки по Заказу #{order_id}!</b>\nПожалуйста, переделайте фото и отправьте заново.",
        f"⚠️ <b>管理员驳回了订单 #{order_id} 的打包照片！</b>\n请重新拍摄清晰的照片并再次提交。",
        f"⚠️ <b>Admin rejected packing photos for Order #{order_id}!</b>\nPlease retake and resubmit the photos."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_ok_deliv_"))
async def admin_approve_delivery(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "DELIVERED"
            await session.commit()

    await callback.message.edit_text(
        t("adm_msg_approved_deliv", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_bad_deliv_"))
async def admin_reject_delivery_photos(callback: CallbackQuery):
    user, _ = await get_or_create_user(callback.from_user)
    lang = user.lang or "ru"
    order_id = int(callback.data.split("_")[3])

    async with AsyncSessionLocal() as session:
        res_m = await session.execute(
            select(Media).where(Media.order_id == order_id, Media.media_type == "delivery_photo")
        )
        for m in res_m.scalars().all():
            if os.path.exists(m.file_path):
                try:
                    os.remove(m.file_path)
                except Exception:
                    pass
        await session.execute(
            delete(Media).where(Media.order_id == order_id, Media.media_type == "delivery_photo")
        )

        res = await session.execute(select(Order).where(Order.id == order_id))
        order = res.scalar_one_or_none()
        if order:
            order.status = "IN_TRANSIT"
            await session.commit()

    await callback.message.edit_text(
        t("adm_msg_rejected_deliv", lang, order_id=order_id),
        parse_mode="HTML"
    )
    await notify_role_users(
        callback.bot,
        "driver",
        f"⚠️ <b>Администратор отклонил фото сдачи груза по Заказу #{order_id}!</b>\nПожалуйста, загрузите корректные подтверждающие фото заново.",
        f"⚠️ <b>管理员驳回了订单 #{order_id} 的送达照片！</b>\n请重新上传清晰的签收或道口照片。",
        f"⚠️ <b>Admin rejected delivery photos for Order #{order_id}!</b>\nPlease upload new confirmation photos."
    )
    await callback.answer()
