from typing import List

TRANSLATIONS = {
    # --- КНОПКИ НИЖНЕЙ ПАНЕЛИ (REPLY KEYBOARD) ---
    "btn_new_order": {
        "ru": "➕ Создать заявку FBO",
        "zh": "➕ 创建FBO入仓单",
        "en": "➕ Create FBO Order",
    },
    "btn_my_orders": {
        "ru": "📋 Мои заявки",
        "zh": "📋 我的入仓单",
        "en": "📋 My Orders",
    },
    "btn_loader_tasks": {
        "ru": "📦 Задачи на сборку",
        "zh": "📦 待打包任务",
        "en": "📦 Packing Tasks",
    },
    "btn_admin_tasks": {
        "ru": "📊 Задачи на проверку",
        "zh": "📊 待审核任务",
        "en": "📊 Review Tasks",
    },
    "btn_driver_tasks": {
        "ru": "🚚 Рейсы (В работу / В пути)",
        "zh": "🚚 运输任务 (待发运/在途)",
        "en": "🚚 Trips (To Dispatch / In Transit)",
    },
    "btn_lang": {
        "ru": "🌐 Язык / 语言 / Lang",
        "zh": "🌐 语言 / Язык / Lang",
        "en": "🌐 Lang / Язык / 语言",
    },
    "btn_debug": {
        "ru": "🔄 Сменить роль (Debug)",
        "zh": "🔄 切换角色 (Debug)",
        "en": "🔄 Switch Role (Debug)",
    },
    "btn_cancel_order": {
        "ru": "❌ Отменить заявку",
        "zh": "❌ 取消申请",
        "en": "❌ Cancel Order",
    },
    "btn_submit_order": {
        "ru": "✅ Завершить и отправить",
        "zh": "✅ 完成并提交审核",
        "en": "✅ Finish & Submit",
    },
    "btn_cancel_photos": {
        "ru": "🔙 Выйти из режима фото",
        "zh": "🔙 退出拍照模式",
        "en": "🔙 Exit Photo Mode",
    },
    "btn_create_invite": {
        "ru": "🔑 Создать инвайт",
        "zh": "🔑 生成邀请码",
        "en": "🔑 Create Invite",
    },

    # --- НАЗВАНИЯ РОЛЕЙ ---
    "role_client": {"ru": "Клиент", "zh": "客户 (卖家)", "en": "Client"},
    "role_loader": {"ru": "Грузчик (Склад)", "zh": "仓库打包员", "en": "Warehouse Loader"},
    "role_admin": {"ru": "Администратор", "zh": "管理员", "en": "Administrator"},
    "role_driver": {"ru": "Водитель", "zh": "司机", "en": "Driver"},

    # --- ОБЩИЕ СООБЩЕНИЯ И СМЕНА ЯЗЫКА ---
    "welcome": {
        "ru": "👋 Добро пожаловать в <b>MOSFBO</b>!\nВаша роль: <b>{role}</b>\nИспользуйте кнопки внизу экрана.",
        "zh": "👋 欢迎使用 <b>MOSFBO</b> 物流系统！\n当前角色：<b>{role}</b>\n请使用屏幕下方的菜单按钮。",
        "en": "👋 Welcome to <b>MOSFBO</b>!\nYour role: <b>{role}</b>\nUse the buttons at the bottom of the screen.",
    },
    "choose_lang": {
        "ru": "🌐 Выберите язык интерфейса / 请选择语言 / Select language:",
        "zh": "🌐 请选择界面语言 / Выберите язык / Select language:",
        "en": "🌐 Select interface language / Выберите язык / 请选择语言:",
    },
    "lang_changed": {
        "ru": "✅ Язык интерфейса переключен на: <b>Русский</b>",
        "zh": "✅ 界面语言已切换为：<b>中文 (简体)</b>",
        "en": "✅ Interface language switched to: <b>English</b>",
    },
    "order_cancelled": {
        "ru": "❌ Оформление заявки отменено.",
        "zh": "❌ 入仓申请已取消。",
        "en": "❌ Order creation cancelled.",
    },
    "photo_mode_cancelled": {
        "ru": "🔙 Вы вышли из режима загрузки фотографий.",
        "zh": "🔙 已退出照片上传模式。",
        "en": "🔙 Exited photo upload mode.",
    },

    # --- СЦЕНАРИЙ ИНВАЙТОВ И АВТОРИЗАЦИИ ---
    "invite_welcome": {
        "ru": "🔒 <b>Добро пожаловать в систему MOSFBO!</b>\n\nДля доступа к боту введите ваш одноразовый инвайт-код, полученный от администратора:",
        "zh": "🔒 <b>欢迎使用 MOSFBO 系统！</b>\n\n为了访问机器人，请输入管理员发给您的单次邀请码：",
        "en": "🔒 <b>Welcome to MOSFBO!</b>\n\nEnter your one-time invite code received from the administrator:",
    },
    "invite_invalid": {
        "ru": "❌ <b>Неверный или уже использованный код!</b> Попробуйте ввести корректный инвайт-код:",
        "zh": "❌ <b>邀请码无效或已被使用！</b> 请输入正确的邀请码：",
        "en": "❌ <b>Invalid or already used code!</b> Please enter a valid invite code:",
    },
    "invite_success": {
        "ru": "✅ <b>Код успешно активирован!</b> Ваша роль: <b>{role}</b>\n\n",
        "zh": "✅ <b>邀请码激活成功！</b> 您的角色：<b>{role}</b>\n\n",
        "en": "✅ <b>Code successfully activated!</b> Your role: <b>{role}</b>\n\n",
    },
    "invite_panel_title": {
        "ru": "🔑 <b>Панель генерации инвайт-кодов</b>\n\nВыберите роль, для которой нужно создать случайный одноразовый код:",
        "zh": "🔑 <b>邀请码生成面板</b>\n\n请选择要为其创建随机邀请码的角色：",
        "en": "🔑 <b>Invite Code Generator Panel</b>\n\nSelect a role to generate a random one-time code:",
    },
    "invite_created": {
        "ru": "🔑 <b>Случайный инвайт-код создан!</b>\n\nРоль: <b>{role_title}</b> (<code>{target_role}</code>)\nКод: <code>{code}</code>\n\nОтправьте этот одноразовый код пользователю.",
        "zh": "🔑 <b>随机邀请码已创建！</b>\n\n角色：<b>{role_title}</b> (<code>{target_role}</code>)\n邀请码：<code>{code}</code>\n\n请将此单次邀请码发送给用户。",
        "en": "🔑 <b>Random invite code created!</b>\n\nRole: <b>{role_title}</b> (<code>{target_role}</code>)\nCode: <code>{code}</code>\n\nSend this one-time code to the user.",
    },
    "err_no_rights": {
        "ru": "⛔ У вас нет прав для генерации инвайт-кодов.",
        "zh": "⛔ 您没有权限生成邀请码。",
        "en": "⛔ You do not have permission to generate invite codes.",
    },

    # --- СЦЕНАРИЙ КЛИЕНТА ---
    "using_existing_company": {
        "ru": "✅ Используем вашу компанию: <b>{company}</b>",
        "zh": "✅ 使用您已保存的公司/店铺名称：<b>{company}</b>",
        "en": "✅ Using your saved company: <b>{company}</b>",
    },
    "ask_company": {
        "ru": "🏢 Введите название вашей компании (например: <i>ООО Ништяк / 飞翔贸易</i>):",
        "zh": "🏢 请输入您的公司或店铺名称（例如：<i>飞翔贸易 / ООО Ништяк</i>）：",
        "en": "🏢 Enter your company or store name (e.g., <i>FlyTrade LLC / 飞翔</i>):",
    },
    "ask_excel_file": {
        "ru": (
            "Отправьте файлы поставки удобным способом:\n"
            "• <b>Одним архивом .zip</b> (с таблицами Excel и этикетками PDF внутри)\n"
            "• Или <b>все файлы пачкой</b> (.xls, .xlsx и .pdf россыпью)"
        ),
        "zh": (
            "请通过以下任一方式发送入仓文件：\n"
            "• 发送一个 <b>.zip 压缩包</b>（内含所有 Excel 表格和 PDF 箱唛）\n"
            "• 或直接 <b>批量发送所有文件</b>（可同时选中多个 .xls/.xlsx 表格与 .pdf 箱唛直接发送）"
        ),
        "en": (
            "Send your shipment files in any convenient way:\n"
            "• As a single <b>.zip archive</b> (containing Excel spreadsheets and PDF labels)\n"
            "• Or send <b>all files in a batch</b> (.xls, .xlsx, and .pdf files together)"
        ),
    },
    "company_saved_ask_excel": {
        "ru": (
            "✅ Компания <b>{company}</b> сохранена.\n\n"
            "Отправьте файлы поставки удобным способом:\n"
            "• <b>Одним архивом .zip</b> (с таблицами Excel и этикетками PDF внутри)\n"
            "• Или <b>все файлы пачкой</b> (.xls, .xlsx и .pdf россыпью)"
        ),
        "zh": (
            "✅ 公司名称 <b>{company}</b> 已保存。\n\n"
            "请通过以下任一方式发送入仓文件：\n"
            "• 发送一个 <b>.zip 压缩包</b>（内含所有 Excel 表格和 PDF 箱唛）\n"
            "• 或直接 <b>批量发送所有文件</b>（可同时选中多个 .xls/.xlsx 表格与 .pdf 箱唛直接发送）"
        ),
        "en": (
            "✅ Company <b>{company}</b> saved.\n\n"
            "Send your shipment files in any convenient way:\n"
            "• As a single <b>.zip archive</b> (containing Excel spreadsheets and PDF labels)\n"
            "• Or send <b>all files in a batch</b> (.xls, .xlsx, and .pdf files together)"
        ),
    },
    "err_not_excel": {
        "ru": "⚠️ Поддерживаются только таблицы (<b>.xls, .xlsx</b>), этикетки (<b>.pdf</b>) или архивы (<b>.zip</b>).\nОтправьте файлы пачкой или одним .zip-архивом.",
        "zh": "⚠️ 仅支持 Excel表格 (<b>.xls, .xlsx</b>)、箱唛标签 (<b>.pdf</b>) 或 <b>.zip</b> 压缩包。\n请直接批量发送文件或发送 .zip 压缩包。",
        "en": "⚠️ Only spreadsheets (<b>.xls, .xlsx</b>), labels (<b>.pdf</b>), or <b>.zip</b> archives are supported.\nPlease send files in a batch or as a .zip archive.",
    },
    "err_zip_no_excel": {
        "ru": "⚠️ Внутри .zip архива не найдено ни одного файла Excel (.xls / .xlsx)!",
        "zh": "⚠️ 在 .zip 压缩包中未找到任何 Excel 表格文件 (.xls / .xlsx)！",
        "en": "⚠️ No Excel spreadsheets (.xls / .xlsx) found inside the .zip archive!",
    },
    "err_need_excel_first": {
        "ru": "⚠️ Сначала загрузите хотя бы одну таблицу плана поставки (.xls / .xlsx) или .zip-архив!",
        "zh": "⚠️ 请先至少上传一份入仓计划 Excel 表格 (.xls / .xlsx) 或 .zip 压缩包！",
        "en": "⚠️ Please upload at least one Excel spreadsheet (.xls / .xlsx) or .zip archive first!",
    },
    "wait_ai_excel": {
        "ru": "⏳ <i>Обрабатываем файлы и анализируем группы поставок...</i>",
        "zh": "⏳ <i>正在接收并解析入仓文件与交货分组...</i>",
        "en": "⏳ <i>Processing files and analyzing supply groups...</i>",
    },
    "excel_parsed_ask_pdf": {
        "ru": (
            "✅ <b>Сводка по заявке #{order_id} обновлена!</b>\n"
            "📍 <b>Склад:</b> {warehouse}\n"
            "🕒 <b>Таймслот:</b> {timeslot}\n\n"
            "➕ Вы можете дослать еще файлы (.xlsx / .pdf / .zip) или нажать кнопку завершения:"
        ),
        "zh": (
            "✅ <b>入仓单 #{order_id} 数据已更新！</b>\n"
            "📍 <b>目标仓库：</b> {warehouse}\n"
            "🕒 预约时间：{timeslot}\n\n"
            "➕ 您可以继续补充发送文件，或点击下方按钮完成提交："
        ),
        "en": (
            "✅ <b>Order #{order_id} summary updated!</b>\n"
            "📍 <b>Warehouse:</b> {warehouse}\n"
            "🕒 <b>Timeslot:</b> {timeslot}\n\n"
            "➕ You can send more files or click Finish below:"
        ),
    },
    "btn_finish_pdfs": {
        "ru": "✅ Готово (Отправить на проверку админу)",
        "zh": "✅ 上传完毕（提交管理员审核）",
        "en": "✅ Done (Submit for Admin Review)",
    },
    "order_sent_to_admin": {
        "ru": (
            "🎉 <b>Заявка #{order_id} оформлена и отправлена на проверку администратору!</b>\n"
            "После подтверждения данных администратором заявка сразу поступит на склад для сборки."
        ),
        "zh": (
            "🎉 <b>入仓单 #{order_id} 已提交，正在等待管理员初审！</b>\n"
            "管理员核对数据无误后，将立即安排仓库打包。"
        ),
        "en": (
            "🎉 <b>Order #{order_id} submitted for administrator review!</b>\n"
            "Once verified by the admin, it will be sent to the warehouse for packing."
        ),
    },
    "order_completed_toast": {
        "ru": "✨ Заявка успешно оформлена.",
        "zh": "✨ 入仓申请已成功提交。",
        "en": "✨ Order successfully submitted.",
    },
    "no_client_orders": {
        "ru": "У вас пока нет активных заявок.",
        "zh": "您目前没有进行中的入仓单。",
        "en": "You have no active orders at the moment.",
    },

    # --- СЦЕНАРИЙ ГРУЗЧИКА И ВОДИТЕЛЯ ---
    "no_loader_tasks": {
        "ru": "✅ Нет заказов, ожидающих сборки на складе.",
        "zh": "✅ 当前没有需要打包的仓库任务。",
        "en": "✅ No orders waiting for packing.",
    },
    "loader_task_header": {
        "ru": (
            "📦 <b>ЗАКАЗ #{order_id} (СБОРКА)</b>\n"
            "🏢 Клиент: <b>{company}</b>\n"
            "📍 Склад: <b>{warehouse}</b>\n"
            "🕒 Таймслот: <b>{timeslot}</b>\n"
            "📊 Групп: <b>{groups}</b> | Коробок: <b>{boxes}</b>"
        ),
        "zh": (
            "📦 <b>订单 #{order_id} (待打包)</b>\n"
            "🏢 客户: <b>{company}</b>\n"
            "📍 仓库: <b>{warehouse}</b>\n"
            "🕒 预约时间: <b>{timeslot}</b>\n"
            "📊 分组: <b>{groups}</b> | 总箱数: <b>{boxes}</b>"
        ),
        "en": (
            "📦 <b>ORDER #{order_id} (PACKING)</b>\n"
            "🏢 Client: <b>{company}</b>\n"
            "📍 Warehouse: <b>{warehouse}</b>\n"
            "🕒 Timeslot: <b>{timeslot}</b>\n"
            "📊 Groups: <b>{groups}</b> | Boxes: <b>{boxes}</b>"
        ),
    },
    "btn_start_pack_photos": {
        "ru": "📸 Загрузить фото сборки (#{order_id})",
        "zh": "📸 上传打包照片 (订单 #{order_id})",
        "en": "📸 Upload Packing Photos (#{order_id})",
    },
    "loader_photo_status": {
        "ru": (
            "📷 <b>Заказ #{order_id}: Загрузка фото сборки</b>\n"
            "Отправьте фото (можно пачкой). Загружено: <b>{count} шт.</b>"
        ),
        "zh": (
            "📷 <b>订单 #{order_id}：上传打包照片</b>\n"
            "请发送照片（支持多选批量发送）。已上传：<b>{count} 张</b>"
        ),
        "en": (
            "📷 <b>Order #{order_id}: Packing Photo Upload</b>\n"
            "Send photos (batch upload supported). Uploaded: <b>{count}</b>"
        ),
    },
    "driver_photo_status": {
        "ru": (
            "📷 <b>Заказ #{order_id}: Загрузка фото сдачи груза</b>\n"
            "Отправьте фото (можно пачкой). Загружено: <b>{count} шт.</b>"
        ),
        "zh": (
            "📷 <b>订单 #{order_id}：上传送达签收照片</b>\n"
            "请发送照片（支持多选批量发送）。已上传：<b>{count} 张</b>"
        ),
        "en": (
            "📷 <b>Order #{order_id}: Delivery Photo Upload</b>\n"
            "Send photos (batch upload supported). Uploaded: <b>{count}</b>"
        ),
    },
    "err_expected_photo": {
        "ru": "⚠️ Пожалуйста, отправьте фотографию или нажмите кнопку завершения / отмены.",
        "zh": "⚠️ 请发送照片，或点击完成 / 退出按钮。",
        "en": "⚠️ Please send a photo, or click the finish / exit button.",
    },
    "err_no_photos_uploaded": {
        "ru": "⚠️ Сначала отправьте хотя бы одно фото!",
        "zh": "⚠️ 请先至少上传一张照片！",
        "en": "⚠️ Please upload at least one photo first!",
    },
    "btn_finish_photos": {
        "ru": "✅ Отправить все фото на проверку админу",
        "zh": "✅ 提交全部照片给管理员审核",
        "en": "✅ Submit All Photos for Admin Review",
    },
    "photos_sent_to_admin": {
        "ru": "⏳ <b>Фотоотчет по Заказу #{order_id} отправлен на проверку администратору!</b>\nЗаказ скрыт из вашего списка задач до решения админа.",
        "zh": "⏳ <b>订单 #{order_id} 的照片已提交管理员审核！</b>\n审核期间该任务已从您的待办列表中隐藏。",
        "en": "⏳ <b>Photo report for Order #{order_id} sent to admin for review!</b>\nThe task is hidden from your queue pending approval.",
    },
    "no_driver_tasks": {
        "ru": "✅ Нет доступных рейсов для отгрузки.",
        "zh": "✅ 当前没有待发运或在途的运输任务。",
        "en": "✅ No active trips available.",
    },
    "driver_task_card": {
        "ru": (
            "🚚 <b>Заказ #{order_id}</b> | Статус: <code>{status}</code>\n"
            "🏢 Клиент: {company}\n"
            "📍 Склад: <b>{warehouse}</b>\n"
            "🕒 Таймслот: <b>{timeslot}</b>\n"
            "📦 Коробок: <b>{boxes}</b>"
        ),
        "zh": (
            "🚚 <b>订单 #{order_id}</b> | 状态: <code>{status}</code>\n"
            "🏢 客户: {company}\n"
            "📍 仓库: <b>{warehouse}</b>\n"
            "🕒 预约时间: <b>{timeslot}</b>\n"
            "📦 总箱数: <b>{boxes}</b>"
        ),
        "en": (
            "🚚 <b>Order #{order_id}</b> | Status: <code>{status}</code>\n"
            "🏢 Client: {company}\n"
            "📍 Warehouse: <b>{warehouse}</b>\n"
            "🕒 Timeslot: <b>{timeslot}</b>\n"
            "📦 Boxes: <b>{boxes}</b>"
        ),
    },
    "driver_in_transit": {
        "ru": "🛣 <b>Заказ #{order_id} переведен в статус «В ПУТИ» (IN_TRANSIT)!</b>\nПо прибытии и сдаче груза загрузите подтверждающие фото:",
        "zh": "🛣 <b>订单 #{order_id} 已转为“运输中” (IN_TRANSIT)！</b>\n送达交货后请点击下方按钮上传照片：",
        "en": "🛣 <b>Order #{order_id} is now IN_TRANSIT!</b>\nOnce delivered, upload confirmation photos below:",
    },
    "btn_driver_start": {
        "ru": "🚚 Принять и выехать (В пути)",
        "zh": "🚚 接单发车 (转为运输中)",
        "en": "🚚 Accept & Depart (In Transit)",
    },
    "btn_driver_photos": {
        "ru": "🏁 Груз сдан (Загрузить фото)",
        "zh": "🏁 货物已送达 (上传签收/道口照片)",
        "en": "🏁 Cargo Delivered (Upload Photos)",
    },

    # --- СЦЕНАРИЙ АДМИНИСТРАТОРА ---
    "no_admin_tasks": {
        "ru": "✅ <b>Все задачи выполнены!</b>\nСейчас нет заказов, требующих вашей проверки или подтверждения.",
        "zh": "✅ <b>所有待办已处理完毕！</b>\n当前没有需要您审核或确认的订单.",
        "en": "✅ <b>All caught up!</b>\nThere are no orders requiring your review right now.",
    },
    "admin_stage_check": {
        "ru": "🔍 ЭТАП 1: Первичная проверка новой заявки клиента",
        "zh": "🔍 阶段 1：客户新建入仓单初审",
        "en": "🔍 STAGE 1: Initial Client Order Verification",
    },
    "admin_stage_pack": {
        "ru": "📦 ЭТАП 2: Проверка фотофиксации сборки (Склад)",
        "zh": "📦 阶段 2：仓库打包照片审核",
        "en": "📦 STAGE 2: Warehouse Packing Photo Review",
    },
    "admin_stage_deliv": {
        "ru": "🚚 ЭТАП 3: Проверка фотофиксации сдачи груза (Водитель)",
        "zh": "🔍 阶段 3：司机送达照片审核",
        "en": "🔍 STAGE 3: Driver Delivery Photo Review",
    },
    "admin_card_check": {
        "ru": (
            "<b>{stage}</b>\n"
            "🗂 <b>Заказ #{order_id}</b> | Клиент: <b>{company}</b>\n"
            "📍 Склад: <b>{warehouse}</b> ({timeslot})\n"
            "📦 <b>Коробок ({boxes}) / PDF ({pdfs}):</b>\n{groups_summary}"
        ),
        "zh": (
            "<b>{stage}</b>\n"
            "🗂 <b>订单 #{order_id}</b> | 客户: <b>{company}</b>\n"
            "📍 仓库: <b>{warehouse}</b> ({timeslot})\n"
            "📦 <b>总箱数 ({boxes}) / PDF数 ({pdfs}):</b>\n{groups_summary}"
        ),
        "en": (
            "<b>{stage}</b>\n"
            "🗂 <b>Order #{order_id}</b> | Client: <b>{company}</b>\n"
            "📍 Warehouse: <b>{warehouse}</b> ({timeslot})\n"
            "📦 <b>Boxes ({boxes}) / PDFs ({pdfs}):</b>\n{groups_summary}"
        ),
    },
    "admin_card_photos": {
        "ru": (
            "<b>{stage}</b>\n"
            "🗂 <b>Заказ #{order_id}</b> | Клиент: <b>{company}</b>\n"
            "📍 Склад: {warehouse} ({timeslot})\n"
            "📸 Загружено фото: <b>{photos_count} шт.</b>"
        ),
        "zh": (
            "<b>{stage}</b>\n"
            "🗂 <b>订单 #{order_id}</b> | 客户: <b>{company}</b>\n"
            "📍 仓库: {warehouse} ({timeslot})\n"
            "📸 已上传照片: <b>{photos_count} 张</b>"
        ),
        "en": (
            "<b>{stage}</b>\n"
            "🗂 <b>Order #{order_id}</b> | Client: <b>{company}</b>\n"
            "📍 Warehouse: {warehouse} ({timeslot})\n"
            "📸 Photos uploaded: <b>{photos_count}</b>"
        ),
    },
    "btn_adm_ok_new": {
        "ru": "✅ Данные верны (Передать на склад)",
        "zh": "✅ 审核通过 (发往仓库打包)",
        "en": "✅ Approve Data (Send to Warehouse)",
    },
    "btn_adm_bad_new": {
        "ru": "❌ Отклонить заявку",
        "zh": "❌ 驳回此入仓单",
        "en": "❌ Reject Order",
    },
    "btn_adm_ok_pack": {
        "ru": "✅ Принять сборку (Передать водителю)",
        "zh": "✅ 打包合格 (转交司机发运)",
        "en": "✅ Approve Packing (Send to Driver)",
    },
    "btn_adm_bad_pack": {
        "ru": "🔄 Отклонить фото (На переделку грузчику)",
        "zh": "🔄 驳回照片 (退回仓库重拍)",
        "en": "🔄 Reject Photos (Return to Loader)",
    },
    "btn_adm_ok_deliv": {
        "ru": "🏁 Принять доставку (Завершить заказ)",
        "zh": "🏁 确认送达 (完结订单)",
        "en": "🏁 Approve Delivery (Complete Order)",
    },
    "btn_adm_bad_deliv": {
        "ru": "🔄 Отклонить фото (Вернуть водителю)",
        "zh": "🔄 驳回照片 (要求司机重拍)",
        "en": "🔄 Reject Photos (Return to Driver)",
    },
    "adm_msg_approved_new": {
        "ru": "✅ <b>Заказ #{order_id} проверен и передан на склад (READY_FOR_PACKING)!</b>",
        "zh": "✅ <b>订单 #{order_id} 审核通过，已发往仓库打包 (READY_FOR_PACKING)！</b>",
        "en": "✅ <b>Order #{order_id} verified and sent to warehouse (READY_FOR_PACKING)!</b>",
    },
    "adm_msg_rejected_new": {
        "ru": "❌ <b>Заявка #{order_id} отклонена (REJECTED).</b>",
        "zh": "❌ <b>订单 #{order_id} 已被驳回 (REJECTED)。</b>",
        "en": "❌ <b>Order #{order_id} has been rejected (REJECTED).</b>",
    },
    "adm_msg_approved_pack": {
        "ru": "🚀 <b>Сборка Заказа #{order_id} принята! Передано водителю (DISPATCHED).</b>",
        "zh": "🚀 <b>订单 #{order_id} 打包审核通过！已转交司机待发运 (DISPATCHED)。</b>",
        "en": "🚀 <b>Packing for Order #{order_id} approved! Sent to driver (DISPATCHED).</b>",
    },
    "adm_msg_rejected_pack": {
        "ru": "🔄 <b>Фото сборки по Заказу #{order_id} отклонены!</b>\nЗаказ возвращен грузчику на переделку.",
        "zh": "🔄 <b>订单 #{order_id} 的打包照片已被驳回！</b>\n已退回给仓库打包员重新拍摄。",
        "en": "🔄 <b>Packing photos for Order #{order_id} rejected!</b>\nOrder returned to loader for retake.",
    },
    "adm_msg_approved_deliv": {
        "ru": "🏁 <b>Доставка Заказа #{order_id} подтверждена (DELIVERED)!</b>\nЗаказ полностью завершен и перенесен в архив.",
        "zh": "🏁 <b>订单 #{order_id} 送达确认完毕 (DELIVERED)！</b>\n该订单已完结并移入归档。",
        "en": "🏁 <b>Delivery for Order #{order_id} confirmed (DELIVERED)!</b>\nOrder completed and archived.",
    },
    "adm_msg_rejected_deliv": {
        "ru": "🔄 <b>Фото сдачи груза по Заказу #{order_id} отклонены!</b>\nЗаказ возвращен водителю на повторную фотофиксацию.",
        "zh": "🔄 <b>订单 #{order_id} 的送达照片已被驳回！</b>\n已退回给司机要求重新拍照上传。",
        "en": "🔄 <b>Delivery photos for Order #{order_id} rejected!</b>\nOrder returned to driver for new photos.",
    },
}


def t(key: str, lang: str = "ru", **kwargs) -> str:
    """Возвращает переведенную строку по ключу и языку с подстановкой параметров."""
    lang = lang if lang in ("ru", "zh", "en") else "ru"
    template = TRANSLATIONS.get(key, {}).get(lang) or TRANSLATIONS.get(key, {}).get("ru", key)
    if kwargs:
        return template.format(**kwargs)
    return template


def btn_all(key: str) -> List[str]:
    """Возвращает список вариантов текста кнопки на всех языках для фильтров Aiogram."""
    return list(TRANSLATIONS.get(key, {}).values())
