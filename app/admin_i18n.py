# D:\mosfbo\app\admin_i18n.py

ADMIN_TRANSLATIONS = {
    "title": {
        "ru": "MOSFBO — Пульт начальника склада",
        "zh": "MOSFBO — 仓库管理后台",
        "en": "MOSFBO — Warehouse Management",
    },
    "subtitle": {
        "ru": "Оперативный пульт администратора",
        "zh": "管理员运营控制台",
        "en": "Admin Operations Control",
    },
    "active_shipments": {
        "ru": "🟢 Активные поставки",
        "zh": "🟢 进行中的货品",
        "en": "🟢 Active Shipments",
    },
    "completed_archive": {
        "ru": "✅ Завершённые (Архив)",
        "zh": "✅ 已完成 (归档)",
        "en": "✅ Completed (Archive)",
    },
    "auto_refresh": {
        "ru": "Автообновление каждые 5 сек.",
        "zh": "每5秒自动刷新",
        "en": "Auto-refresh every 5s",
    },
    "th_id": {
        "ru": "№",
        "zh": "编号",
        "en": "#",
    },
    "th_client": {
        "ru": "Клиент (Компания)",
        "zh": "客户 (公司)",
        "en": "Client (Company)",
    },
    "th_status": {
        "ru": "Статус",
        "zh": "状态",
        "en": "Status",
    },
    "th_warehouse_slot": {
        "ru": "Склад / Таймслот",
        "zh": "仓库 / 预约时间段",
        "en": "Warehouse / Timeslot",
    },
    "th_parcels_pdf": {
        "ru": "Партии (Supply ID) & PDF",
        "zh": "批次 (Supply ID) & PDF",
        "en": "Batches (Supply ID) & PDF",
    },
    "th_photos": {
        "ru": "Фотоотчеты",
        "zh": "照片报告",
        "en": "Photo Reports",
    },
    "th_docs": {
        "ru": "Документы",
        "zh": "文档",
        "en": "Documents",
    },
    "th_actions": {
        "ru": "Быстрые действия",
        "zh": "快捷操作",
        "en": "Actions",
    },
    "no_active": {
        "ru": "Нет активных заказов в работе.",
        "zh": "当前没有进行中的订单。",
        "en": "No active orders in progress.",
    },
    "no_completed": {
        "ru": "Архив завершённых заказов пока пуст.",
        "zh": "已完成订单归档目前为空。",
        "en": "Completed archive is empty.",
    },
    "total_boxes": {
        "ru": "Всего коробок",
        "zh": "总箱数",
        "en": "Total boxes",
    },
    "no_data": {
        "ru": "Нет данных",
        "zh": "暂无数据",
        "en": "No data",
    },
    "no_photos": {
        "ru": "Нет фото",
        "zh": "暂无照片",
        "en": "No photos",
    },
    "in_progress": {
        "ru": "В процессе",
        "zh": "处理中",
        "en": "In progress",
    },
    # Кнопки быстрых действий
    "btn_approve": {
        "ru": "✅ Одобрить",
        "zh": "✅ 审核通过",
        "en": "✅ Approve",
    },
    "btn_reject": {
        "ru": "❌ Отклонить",
        "zh": "❌ 驳回",
        "en": "❌ Reject",
    },
    "btn_approve_pack": {
        "ru": "✅ Принять сборку",
        "zh": "✅ 确认打包合格",
        "en": "✅ Approve Packing",
    },
    "btn_reject_pack": {
        "ru": "🔄 На переделку",
        "zh": "🔄 退回重拍",
        "en": "🔄 Return to Loader",
    },
    "btn_finish_order": {
        "ru": "🏁 Завершить заказ",
        "zh": "🏁 完结订单",
        "en": "🏁 Complete Order",
    },
    "btn_reject_deliv": {
        "ru": "🔄 На пересдачу",
        "zh": "🔄 要求重新送达",
        "en": "🔄 Retake Delivery",
    },
    # Статусы
    "status_wait_admin": {
        "ru": "🔍 Ждет проверки",
        "zh": "🔍 待审核",
        "en": "🔍 Waiting Admin Review",
    },
    "status_packing": {
        "ru": "📦 На сборке",
        "zh": "📦 仓库打包中",
        "en": "📦 Packing in Progress",
    },
    "status_wait_pack_photo": {
        "ru": "📸 Проверка фото склада",
        "zh": "📸 仓库照片审核",
        "en": "📸 Review Packing Photos",
    },
    "status_dispatched": {
        "ru": "🚀 Готов к выезду",
        "zh": "🚀 待发运",
        "en": "🚀 Ready for Dispatch",
    },
    "status_transit": {
        "ru": "🚚 В пути",
        "zh": "🚚 运输中",
        "en": "🚚 In Transit",
    },
    "status_wait_deliv_photo": {
        "ru": "📸 Проверка фото сдачи",
        "zh": "📸 送达照片审核",
        "en": "📸 Review Delivery Photos",
    },
    "status_delivered": {
        "ru": "✅ Доставлен",
        "zh": "✅ 已送达",
        "en": "✅ Delivered",
    },
    "status_rejected": {
        "ru": "❌ Отклонен",
        "zh": "❌ 已驳回",
        "en": "❌ Rejected",
    }
}

def gt(key: str, lang: str = "ru") -> str:
    lang = lang if lang in ("ru", "zh", "en") else "ru"
    return ADMIN_TRANSLATIONS.get(key, {}).get(lang, ADMIN_TRANSLATIONS.get(key, {}).get("ru", key))