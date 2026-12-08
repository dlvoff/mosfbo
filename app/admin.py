from collections import defaultdict
from typing import Optional
from fastapi import FastAPI
from starlette.requests import Request
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from markupsafe import Markup

from app.database import engine
from app.models import User, Order, Parcel, OrderPdf, Media


def get_file_url(file_path: Optional[str]) -> Optional[str]:
    if not file_path:
        return None
    clean_path = file_path.replace("\\", "/")
    if "uploads/" in clean_path:
        clean_path = clean_path.split("uploads/", 1)[1]
    return f"/uploads/{clean_path.lstrip('/')}"


def render_order_groups(order: Order) -> Markup:
    """Рендерит сгруппированную сводку по Supply ID + SKU + кнопки PDF прямо в строке заказа."""
    if not order.parcels:
        return Markup("<span style='color: #888;'>Нет коробок</span>")

    groups = defaultdict(list)
    for p in order.parcels:
        groups[p.supply_id or "GENERAL"].append(p)

    pdf_map = {pdf.supply_id: pdf.file_path for pdf in (order.pdf_files or []) if pdf.supply_id}

    html_blocks = []
    for sup_id, p_list in groups.items():
        sku_counts = defaultdict(int)
        for p in p_list:
            sku_counts[p.sku] += 1
        sku_str = ", ".join([f"<code>{sku}</code> ({cnt} кор.)" for sku, cnt in sku_counts.items()])

        pdf_link = ""
        if sup_id in pdf_map:
            url = get_file_url(pdf_map[sup_id])
            pdf_link = f' <a href="{url}" target="_blank" style="text-decoration:none; font-weight:bold;">[📄 PDF]</a>'

        html_blocks.append(
            f"<div style='margin-bottom: 6px; padding: 4px 8px; background: #f8f9fa; border-left: 3px solid #0d6efd; border-radius: 4px;'>"
            f"<b>Партия {sup_id}</b> ({len(p_list)} мест){pdf_link}<br>"
            f"<small style='color: #555;'>{sku_str}</small>"
            f"</div>"
        )
    return Markup("".join(html_blocks))


def render_order_media(order: Order) -> Markup:
    """Группирует превью фотоотчетов по этапам: Склад и Доставка."""
    if not order.media:
        return Markup("<span style='color: #888;'>Нет фото</span>")

    packing_html = []
    delivery_html = []
    for m in order.media:
        url = get_file_url(m.file_path)
        if not url:
            continue
        img_tag = (
            f'<a href="{url}" target="_blank" style="margin-right:4px;">'
            f'<img src="{url}" style="height:45px; width:45px; object-fit:cover; border-radius:4px; border:1px solid #ccc;" />'
            f'</a>'
        )
        if m.media_type == "packing_photo":
            packing_html.append(img_tag)
        else:
            delivery_html.append(img_tag)

    parts = []
    if packing_html:
        parts.append(f"<div><small><b>📦 Склад:</b></small><br>{''.join(packing_html)}</div>")
    if delivery_html:
        parts.append(f"<div style='margin-top:4px;'><small><b>🚚 Сдача:</b></small><br>{''.join(delivery_html)}</div>")

    return Markup("".join(parts))


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        if form.get("username") == "admin" and form.get("password") == "admin123":
            request.session.update({"token": "mosfbo_admin_token"})
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return request.session.get("token") == "mosfbo_admin_token"


# --- 1. ГЛАВНЫЙ ДАШБОРД ЗАКАЗОВ ---
class OrderAdmin(ModelView, model=Order):
    category = "📦 Управление поставками"
    name = "Заказ FBO (Сводка)"
    name_plural = "Заказы FBO (Единое окно)"
    icon = "fa-solid fa-layer-group"

    column_list = [
        Order.id,
        Order.client,
        Order.status,
        Order.warehouse,
        Order.timeslot,
        Order.parcels,
        Order.media,
        Order.excel_path,
        Order.created_at,
    ]
    column_labels = {
        Order.id: "№ Заказа",
        Order.client: "Клиент (Компания)",
        Order.status: "Статус",
        Order.warehouse: "Склад МП",
        Order.timeslot: "Таймслот",
        Order.parcels: "Группы поставок (Supply ID) и PDF",
        Order.media: "Фотоотчеты",
        Order.excel_path: "Исходный Excel",
        Order.created_at: "Создан",
    }
    column_searchable_list = [Order.warehouse, Order.status, Order.timeslot]
    column_sortable_list = [Order.id, Order.status, Order.created_at]
    column_default_sort = [(Order.id, True)]

    column_formatters = {
        Order.client: lambda m, a: f"{m.client.company_name or 'Без названия'} (@{m.client.username or m.client.tg_id})" if m.client else "—",
        Order.parcels: lambda m, a: render_order_groups(m),
        Order.media: lambda m, a: render_order_media(m),
        Order.excel_path: lambda m, a: Markup(
            f'<a href="{get_file_url(m.excel_path)}" target="_blank">📥 Скачать план (.xls)</a>'
        ) if m.excel_path else "—",
    }


# --- 2. ДЕТАЛЬНЫЙ РЕЕСТР КОРОБОК ---
class ParcelAdmin(ModelView, model=Parcel):
    category = "📦 Управление поставками"
    name = "Коробка"
    name_plural = "Реестр коробок (по группам)"
    icon = "fa-solid fa-boxes-stacked"

    column_list = [
        Parcel.order_id,
        Parcel.supply_id,
        Parcel.sku,
        Parcel.quantity,
        Parcel.box_barcode,
        Parcel.status,
    ]
    column_labels = {
        Parcel.order_id: "№ Заказа",
        Parcel.supply_id: "Группа (Supply ID)",
        Parcel.sku: "Артикул (SKU)",
        Parcel.quantity: "Штук в кор.",
        Parcel.box_barcode: "Штрихкод Ozon/WB",
        Parcel.status: "Статус",
    }
    column_searchable_list = [Parcel.supply_id, Parcel.sku, Parcel.box_barcode]
    column_sortable_list = [Parcel.order_id, Parcel.supply_id, Parcel.sku]
    column_default_sort = [(Parcel.order_id, True), (Parcel.supply_id, False)]


# --- 3. КАТЕГОРИЯ ФАЙЛОВ И МЕДИА ---
class OrderPdfAdmin(ModelView, model=OrderPdf):
    category = "📎 Файлы и отчеты"
    name = "PDF-этикетка"
    name_plural = "PDF-этикетки по группам"
    icon = "fa-solid fa-file-pdf"

    column_list = [OrderPdf.order_id, OrderPdf.supply_id, OrderPdf.file_path]
    column_searchable_list = [OrderPdf.supply_id]
    column_sortable_list = [OrderPdf.order_id, OrderPdf.supply_id]

    column_formatters = {
        OrderPdf.file_path: lambda m, a: Markup(
            f'<a href="{get_file_url(m.file_path)}" target="_blank">📄 Открыть этикетки ({m.supply_id})</a>'
        ) if m.file_path else "—"
    }


class MediaAdmin(ModelView, model=Media):
    category = "📎 Файлы и отчеты"
    name = "Фотоотчет"
    name_plural = "Галерея фотоотчетов"
    icon = "fa-solid fa-camera"

    column_list = [Media.order_id, Media.media_type, Media.uploaded_by, Media.file_path]
    column_searchable_list = [Media.media_type]
    column_sortable_list = [Media.order_id, Media.media_type]

    column_formatters = {
        Media.media_type: lambda m, a: "📦 Сборка (Склад)" if m.media_type == "packing_photo" else "🚚 Сдача (Водитель)",
        Media.file_path: lambda m, a: Markup(
            f'<a href="{get_file_url(m.file_path)}" target="_blank">'
            f'<img src="{get_file_url(m.file_path)}" style="height: 60px; border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.3);" />'
            f'</a>'
        ) if m.file_path else "—"
    }


# --- 4. СИСТЕМНЫЕ СПРАВОЧНИКИ ---
class UserAdmin(ModelView, model=User):
    category = "⚙️ Система"
    name = "Пользователь"
    name_plural = "Пользователи и Роли"
    icon = "fa-solid fa-users-gear"

    column_list = [User.id, User.company_name, User.username, User.tg_id, User.role]
    column_searchable_list = [User.company_name, User.username]
    column_sortable_list = [User.id, User.role]


def setup_admin(app: FastAPI):
    auth_backend = AdminAuth(secret_key="mosfbo-super-secret-session-key")
    admin = Admin(app=app, engine=engine, title="MOSFBO — Центр управления", authentication_backend=auth_backend)

    admin.add_view(OrderAdmin)
    admin.add_view(ParcelAdmin)
    admin.add_view(OrderPdfAdmin)
    admin.add_view(MediaAdmin)
    admin.add_view(UserAdmin)