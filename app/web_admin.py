import os
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload

from app.database import AsyncSessionLocal
from app.models import Order, Media, User
from app.admin_i18n import gt
from app.bot.bot_instance import bot

router = APIRouter(prefix="/admin", tags=["Web Admin"])
templates = Jinja2Templates(directory="app/templates/admin")


async def notify_role_users(role: str, text_ru: str, text_zh: str, text_en: str):
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.role == role))
        users = res.scalars().all()
    for u in users:
        msg_text = text_zh if u.lang == "zh" else (text_en if u.lang == "en" else text_ru)
        try:
            await bot.send_message(u.tg_id, msg_text, parse_mode="HTML")
        except Exception:
            pass


@router.get("/", response_class=HTMLResponse)
async def admin_dashboard(request: Request, lang: str = Query(None)):
    if lang in ("ru", "zh", "en"):
        request.session["admin_lang"] = lang
    
    current_lang = request.session.get("admin_lang", "ru")

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Order)
            .options(
                selectinload(Order.parcels),
                selectinload(Order.media),
                selectinload(Order.pdf_files),
                selectinload(Order.client)
            )
            .where(Order.status != "NEW")
            .order_by(Order.timeslot.asc(), Order.id.asc())
        )
        all_orders = res.scalars().all()

    active_orders = [o for o in all_orders if o.status not in ("DELIVERED", "REJECTED")]
    completed_orders = [o for o in all_orders if o.status in ("DELIVERED", "REJECTED")]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "active_orders": active_orders,
            "completed_orders": completed_orders,
            "current_lang": current_lang,
            "gt": lambda key: gt(key, current_lang)
        }
    )


# --- БЫСТРЫЕ ДЕЙСТВИЯ АДМИНИСТРАТОРА С УВЕДОМЛЕНИЯМИ ---

@router.get("/order/{order_id}/approve_new")
async def approve_new(order_id: int):
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order:
            order.status = "READY_FOR_PACKING"
            await session.commit()
    
    await notify_role_users(
        "loader",
        f"🔔 <b>Новая задача на сборку: Заказ #{order_id}!</b> Откройте «📦 Задачи на сборку».",
        f"🔔 <b>新打包任务：订单 #{order_id}！</b>请点击下方“📦 待打包任务”查看.",
        f"🔔 <b>New packing task: Order #{order_id}!</b> Check your Packing Tasks."
    )
    return RedirectResponse(url="/admin/", status_code=303)


@router.get("/order/{order_id}/reject")
async def reject_order(order_id: int):
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order:
            order.status = "REJECTED"
            await session.commit()
    return RedirectResponse(url="/admin/", status_code=303)


@router.get("/order/{order_id}/approve_pack")
async def approve_pack(order_id: int):
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order:
            order.status = "DISPATCHED"
            await session.commit()

    await notify_role_users(
        "driver",
        f"🔔 <b>Новый рейс готов к погрузке: Заказ #{order_id}!</b>",
        f"🔔 <b>新运输任务待发运：订单 #{order_id}！</b>",
        f"🔔 <b>New trip ready for dispatch: Order #{order_id}!</b>"
    )
    return RedirectResponse(url="/admin/", status_code=303)


@router.get("/order/{order_id}/reject_pack")
async def reject_pack(order_id: int):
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

        order = await session.get(Order, order_id)
        if order:
            order.status = "READY_FOR_PACKING"
            await session.commit()

    await notify_role_users(
        "loader",
        f"⚠️ <b>Администратор отклонил фото сборки по Заказу #{order_id}!</b>\nПожалуйста, переделайте фото и отправьте заново.",
        f"⚠️ <b>管理员驳回了订单 #{order_id} 的打包照片！</b>\n请重新拍摄清晰的照片并再次提交。",
        f"⚠️ <b>Admin rejected packing photos for Order #{order_id}!</b>\nPlease retake and resubmit the photos."
    )
    return RedirectResponse(url="/admin/", status_code=303)


@router.get("/order/{order_id}/approve_deliv")
async def approve_deliv(order_id: int):
    async with AsyncSessionLocal() as session:
        order = await session.get(Order, order_id)
        if order:
            order.status = "DELIVERED"
            await session.commit()
    return RedirectResponse(url="/admin/", status_code=303)


@router.get("/order/{order_id}/reject_deliv")
async def reject_deliv(order_id: int):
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

        order = await session.get(Order, order_id)
        if order:
            order.status = "IN_TRANSIT"
            await session.commit()

    await notify_role_users(
        "driver",
        f"⚠️ <b>Администратор отклонил фото сдачи груза по Заказу #{order_id}!</b>\nПожалуйста, загрузите корректные подтверждающие фото заново.",
        f"⚠️ <b>管理员驳回了订单 #{order_id} 的送达照片！</b>\n请重新上传清晰的签收或道口照片。",
        f"⚠️ <b>Admin rejected delivery photos for Order #{order_id}!</b>\nPlease upload new confirmation photos."
    )
    return RedirectResponse(url="/admin/", status_code=303)
