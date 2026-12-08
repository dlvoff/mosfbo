import asyncio
import os
import re
import shutil
import zipfile
from collections import defaultdict
import pandas as pd
from pypdf import PdfReader, PdfWriter
 
 
MONTHS_RU = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}
 
CN_MONTH_MAP = {
    "十二月": 12, "十一月": 11, "十月": 10,
    "九月": 9, "八月": 8, "七月": 7, "六月": 6,
    "五月": 5, "四月": 4, "三月": 3, "二月": 2, "一月": 1,
    "12月": 12, "11月": 11, "10月": 10,
    "9月": 9, "8月": 8, "7月": 7, "6月": 6,
    "5月": 5, "4月": 4, "3月": 3, "2月": 2, "1月": 1,
}
 
ADDRESS_KEYWORDS = [
    "россия", "область", "шоссе", "улица", "проезд", "д.", "стр.",
    "мо_", "хаб", "рфц", "хоругвино", "вешки", "вёшки", "домодедово",
    "пушкино", "ногинск", "кучино", "мытищи", "регионы", "район", "москва",
]
 
 
def normalize_whitespace(text: str) -> str:
    """Очищает переносы строк, узкие пробелы (\u2009, \xa0) и приводит тире во времени к единому виду."""
    text = re.sub(r"[\s\u2009\xa0]+", " ", str(text))
    text = re.sub(r"(\d{1,2}:\d{2})\s*[–—~-]\s*(\d{1,2}:\d{2})", r"\1 - \2", text)
    return text.strip()
 
 
def parse_timeslot_string(raw_text: str) -> str:
    """Распознает все форматы дат и таймслотов (YYYY/MM/DD, DD日.MM月.YYYY年, DD 十月 и др.) за миллисекунды."""
    if not raw_text:
        return "Не определено"
 
    text = normalize_whitespace(raw_text)
    text_no_tz = re.sub(r"\s*\(UTC[^\)]*\)", "", text, flags=re.IGNORECASE).strip()
 
    time_match = re.search(r"(\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})", text_no_tz)
    time_part = time_match.group(1) if time_match else ""
 
    # 1. Формат YYYY/MM/DD, YYYY-MM-DD, YYYY.MM.DD или YYYY年MM月DD日
    m_ymd = re.search(r"(\d{4})\s*[/\.\-年]\s*(\d{1,2})\s*[/\.\-月]\s*(\d{1,2})\s*日?", text_no_tz)
    if m_ymd:
        year, month, day = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{day} {MONTHS_RU[month]} {year} {time_part}".strip()
 
    # 2. Формат DD日.MM月.YYYY年 или DD.MM.YYYY
    m_dmy = re.search(r"(\d{1,2})\s*日?\s*[\.\-/]\s*(\d{1,2})\s*月?\s*[\.\-/]\s*(\d{4})\s*年?", text_no_tz)
    if m_dmy:
        day, month, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{day} {MONTHS_RU[month]} {year} {time_part}".strip()
 
    # 3. Формат с китайскими месяцами ("12 十月 15:00 - 16:00", "16日 10月 2026年", "10月17日")
    for cn_m, m_num in CN_MONTH_MAP.items():
        if cn_m in text_no_tz:
            m_day = re.search(r"(\d{1,2})\s*日?\s*[\.\s]*" + re.escape(cn_m), text_no_tz)
            if not m_day:
                m_day = re.search(re.escape(cn_m) + r"\s*[\.\s]*(\d{1,2})\s*日?", text_no_tz)
            day = int(m_day.group(1)) if m_day else None
            m_year = re.search(r"(\d{4})\s*年?", text_no_tz)
            year = int(m_year.group(1)) if m_year else None
            m_name = MONTHS_RU[m_num]
            if day and year:
                return f"{day} {m_name} {year} {time_part}".strip()
            elif day:
                return f"{day} {m_name} {time_part}".strip()
 
    # 4. Если дата уже на русском
    m_ru = re.search(
        r"(\d{1,2})\s*(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s*(\d{4})?",
        text_no_tz,
        flags=re.IGNORECASE,
    )
    if m_ru:
        day = int(m_ru.group(1))
        m_name = m_ru.group(2).lower()
        year = m_ru.group(3)
        if year:
            return f"{day} {m_name} {year} {time_part}".strip()
        return f"{day} {m_name} {time_part}".strip()
 
    return "Не определено"
 
 
def strip_timeslot_from_address(addr: str) -> str:
    """Удаляет дату и время из конца строки адреса, если они оказались в одной ячейке."""
    text = normalize_whitespace(addr)
    patterns = [
        r"\d{4}\s*[/\.\-年]\s*\d{1,2}\s*[/\.\-月]\s*\d{1,2}\s*日?\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}.*$",
        r"\d{1,2}\s*日?\s*[\.\-/]\s*\d{1,2}\s*月?\s*[\.\-/]\s*\d{4}\s*年?\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}.*$",
        r"\d{1,2}\s*日?\s*[\.\s]*(?:十二月|十一月|十月|九月|八月|七月|六月|五月|四月|三月|二月|一月|\d{1,2}月)\s*(?:\d{4}\s*年?)?\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}.*$",
        r"\d{1,2}\s*(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s*(?:\d{4}\s*(?:г\.?)?)?\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}.*$",
        r"\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\s*(?:\(UTC[^\)]*\))?$",
    ]
    for pat in patterns:
        text = re.sub(pat, "", text, flags=re.IGNORECASE).strip()
    return text.rstrip(",;- ").strip()
 
 
def _parse_excel_sync(file_path: str) -> dict:
    """Синхронное ядро парсинга Excel (читает файл ровно 1 раз в память)."""
    xls = pd.ExcelFile(file_path)
    target_df = None
    header_idx = 0
 
    for sheet in xls.sheet_names:
        df_temp = xls.parse(sheet_name=sheet, header=None)
        for idx, row in df_temp.head(20).iterrows():
            row_str_low = " ".join([str(val).lower() for val in row.values if not pd.isna(val)])
            has_sku = any(k in row_str_low for k in ["条形码", "sku", "产品代码", "货号", "артикул"])
            has_other = any(k in row_str_low for k in ["数量", "装箱", "箱数", "件数", "箱唛", "交货id", "申请", "штрихкод", "шк гм"])
            if has_sku and has_other:
                target_df = df_temp
                header_idx = idx
                break
        if target_df is not None:
            break
 
    if target_df is None:
        target_df = xls.parse(sheet_name=xls.sheet_names[0], header=None)
 
    df_raw = target_df
    df_data = df_raw.iloc[header_idx + 1:].copy()
    df_data.columns = [str(c).strip() for c in df_raw.iloc[header_idx].values]
    df_data = df_data.dropna(how="all")
 
    warehouse = None
    timeslot_ru = "Не определено"
    loose_time_part = None
 
    header_rows = df_raw.head(header_idx) if header_idx > 0 else df_raw.head(3)
 
    for _, row in header_rows.iterrows():
        addr_parts = []
        for val in row.values:
            if pd.isna(val):
                continue
            cell_str = str(val).strip()
            if not cell_str or cell_str in ("仓库地址", "送仓时间", "目标仓库"):
                continue
 
            norm_cell = normalize_whitespace(cell_str)
            t_match = re.search(r"(\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})", norm_cell)
            if t_match and not loose_time_part:
                loose_time_part = t_match.group(1)
 
            parsed_ts = parse_timeslot_string(cell_str)
            if parsed_ts != "Не определено":
                if timeslot_ru == "Не определено" or (":" in parsed_ts and ":" not in timeslot_ru):
                    timeslot_ru = parsed_ts
 
            low = cell_str.lower()
            has_addr_kw = any(k in low for k in ADDRESS_KEYWORDS)
            if has_addr_kw or parsed_ts == "Не определено":
                if not has_addr_kw and t_match and len(norm_cell) <= 25:
                    continue
                cleaned_part = strip_timeslot_from_address(cell_str)
                if cleaned_part:
                    addr_parts.append(cleaned_part)
 
        row_addr_candidate = " ".join(addr_parts).strip()
        if row_addr_candidate and any(k in row_addr_candidate.lower() for k in ADDRESS_KEYWORDS):
            if not warehouse:
                warehouse = row_addr_candidate
 
    if not warehouse:
        for r_idx, row in header_rows.iterrows():
            for c_idx, val in enumerate(row.values):
                if not pd.isna(val) and ("仓库地址" in str(val) or "目标仓库" in str(val)):
                    if r_idx + 1 < len(df_raw):
                        below_val = df_raw.iloc[r_idx + 1, c_idx]
                        if not pd.isna(below_val) and str(below_val).strip():
                            warehouse = strip_timeslot_from_address(str(below_val))
                            break
            if warehouse:
                break
 
    if not warehouse:
        warehouse = "МО_ОСТАШКОВСКИЙ_3_ХАБ"
 
    if timeslot_ru != "Не определено" and ":" not in timeslot_ru and loose_time_part:
        timeslot_ru = f"{timeslot_ru} {loose_time_part}"
    elif timeslot_ru == "Не определено" and loose_time_part:
        timeslot_ru = loose_time_part
 
    cols = df_data.columns
    sup_col = next((c for c in cols if any(k in c for k in ["交货ID", "申请", "Номер поставки", "ID поставки"])), cols[0])
    sku_col = next((c for c in cols if any(k in c.upper() for k in ["条形码", "SKU", "产品代码", "货号", "АРТИКУЛ"])), cols[1] if len(cols) > 1 else None)
    qty_col = next((c for c in cols if any(k in c for k in ["数量", "装箱", "箱数", "件数", "Количество"])), cols[2] if len(cols) > 2 else None)
 
    barcode_col = next(
        (c for c in cols if ("ozon" in c.lower() or "wb" in c.lower() or "箱唛" in c or "шк гм" in c.lower()) and "pdf" not in c.lower()),
        None,
    )
    if not barcode_col and len(cols) > 3:
        barcode_col = cols[3]
 
    if sup_col in df_data.columns:
        df_data[sup_col] = df_data[sup_col].ffill()
 
    parcels = []
    for _, row in df_data.iterrows():
        supply_id = "GENERAL"
        if sup_col in df_data.columns and not pd.isna(row.get(sup_col)):
            raw_sup = str(row.get(sup_col)).strip().split(".")[0]
            if raw_sup and raw_sup.lower() != "nan":
                supply_id = raw_sup
 
        raw_barcode = row.get(barcode_col) if barcode_col and barcode_col in df_data.columns else None
        if pd.isna(raw_barcode) and sku_col in df_data.columns:
            raw_barcode = row.get(sku_col)
 
        if pd.isna(raw_barcode):
            continue
 
        barcode = str(raw_barcode).strip().split(".")[0]
        if not barcode or barcode.lower() == "nan" or len(barcode) < 5:
            continue
 
        sku = str(row.get(sku_col, "N/A")).strip() if sku_col and sku_col in df_data.columns else "N/A"
        if sku.endswith(".0"):
            sku = sku[:-2]
 
        qty = 1
        if qty_col and qty_col in df_data.columns and not pd.isna(row.get(qty_col)):
            try:
                qty = int(float(row.get(qty_col)))
            except Exception:
                qty = 1
 
        parcels.append({
            "supply_id": supply_id,
            "box_barcode": barcode,
            "sku": sku,
            "quantity": qty,
        })
 
    return {
        "warehouse": warehouse,
        "timeslot": timeslot_ru,
        "parcels": parcels,
    }
 
 
async def parse_excel_order(file_path: str) -> dict:
    """Асинхронная обертка, не блокирующая event loop."""
    return await asyncio.to_thread(_parse_excel_sync, file_path)
 
 
def extract_archive_safe(archive_path: str, extract_to: str):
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
 
 
def match_pdf_supply_id(pdf_path: str, parcels: list) -> str:
    base_name = os.path.splitext(os.path.basename(pdf_path))[0]
    dir_name = os.path.basename(os.path.dirname(pdf_path))
 
    # 1. Мгновенная проверка по имени файла (например, '54-89.pdf' -> supply_id '54/89')
    norm_base = re.sub(r"[\-/\\_ ]+", "-", base_name.strip()).lower()
    for p in parcels:
        sup_id = str(p.get("supply_id", "")).strip()
        barcode = str(p.get("box_barcode", "")).strip()
        if sup_id and sup_id != "GENERAL":
            norm_sup = re.sub(r"[\-/\\_ ]+", "-", sup_id).lower()
            if norm_sup == norm_base or norm_sup in norm_base:
                return sup_id
        if barcode and len(barcode) >= 6 and barcode in base_name:
            return sup_id
 
    # 2. Поиск длинного ID поставки (10+ цифр) в имени файла или папки
    m = re.search(r"(\d{10,})", base_name) or re.search(r"(\d{10,})", dir_name)
    if m:
        return m.group(1)
 
    # 3. Если по имени не совпало — проверяем текст первых 2 страниц PDF
    try:
        reader = PdfReader(pdf_path)
        text_content = ""
        for page in reader.pages[:2]:
            text_content += (page.extract_text() or "") + "\n"
 
        if text_content:
            for p in parcels:
                sup_id = str(p.get("supply_id", ""))
                barcode = str(p.get("box_barcode", ""))
                if sup_id and sup_id != "GENERAL" and len(sup_id) >= 4 and sup_id in text_content:
                    return sup_id
                if barcode and len(barcode) >= 6 and barcode in text_content:
                    return sup_id
    except Exception:
        pass
 
    return "GENERAL"
 
 
def merge_pdfs_by_supply(raw_pdfs: list, pdf_dir: str, parcels: list) -> list:
    grouped_paths = defaultdict(list)
    for item in raw_pdfs:
        sup_id = match_pdf_supply_id(item, parcels)
        grouped_paths[sup_id].append(item)
 
    merged_results = []
    for sup_id, paths in grouped_paths.items():
        # Заменяем слэши и спецсимволы в имени файла (например, 54/89 -> 54_89)
        safe_sup_id = re.sub(r'[\\/*?:"<>|\s]+', "_", str(sup_id)).strip("_") or "GENERAL"
        if len(paths) == 1:
            dest_name = f"Label_{safe_sup_id}.pdf"
            dest_path = os.path.join(pdf_dir, dest_name)
            shutil.copy2(paths[0], dest_path)
            merged_results.append({"supply_id": sup_id, "file_path": dest_path})
        else:
            merger = PdfWriter()
            try:
                for p in paths:
                    merger.append(p)
                dest_name = f"Labels_{safe_sup_id}_merged({len(paths)}pcs).pdf"
                dest_path = os.path.join(pdf_dir, dest_name)
                with open(dest_path, "wb") as out_f:
                    merger.write(out_f)
                merger.close()
                merged_results.append({"supply_id": sup_id, "file_path": dest_path})
            except Exception:
                for p in paths:
                    dest_path = os.path.join(pdf_dir, os.path.basename(p))
                    shutil.copy2(p, dest_path)
                    merged_results.append({"supply_id": sup_id, "file_path": dest_path})
 
    return merged_results
 
 
def _parse_archive_sync(archive_path: str, order_dir: str) -> dict:
    temp_extract_dir = os.path.join(order_dir, "extracted_temp")
    excel_dir = os.path.join(order_dir, "excel")
    pdf_dir = os.path.join(order_dir, "pdfs")
    os.makedirs(excel_dir, exist_ok=True)
    os.makedirs(pdf_dir, exist_ok=True)
 
    extract_archive_safe(archive_path, temp_extract_dir)
 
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
 
    if not found_excels:
        shutil.rmtree(temp_extract_dir, ignore_errors=True)
        raise ValueError("Внутри архива не найдено ни одного файла Excel (.xls / .xlsx)!")
 
    all_parcels = []
    warehouses = []
    timeslots = []
    saved_excel_paths = []
 
    for idx, exc_path in enumerate(found_excels, 1):
        dest_name = f"table_{idx}_{os.path.basename(exc_path)}"
        dest_exc = os.path.join(excel_dir, dest_name)
        shutil.copy2(exc_path, dest_exc)
        saved_excel_paths.append(dest_exc)
 
        parsed = _parse_excel_sync(dest_exc)
        all_parcels.extend(parsed["parcels"])
        if parsed.get("warehouse") and parsed["warehouse"] not in warehouses:
            warehouses.append(parsed["warehouse"])
        if parsed.get("timeslot") and parsed["timeslot"] != "Не определено" and parsed["timeslot"] not in timeslots:
            timeslots.append(parsed["timeslot"])
 
    saved_pdfs = merge_pdfs_by_supply(raw_found_pdfs, pdf_dir, all_parcels)
 
    shutil.rmtree(temp_extract_dir, ignore_errors=True)
 
    return {
        "warehouse": " / ".join(warehouses) if warehouses else "МО_ОСТАШКОВСКИЙ_3_ХАБ",
        "timeslot": " / ".join(timeslots) if timeslots else "Не определено",
        "parcels": all_parcels,
        "excel_paths": saved_excel_paths,
        "pdfs": saved_pdfs,
    }
 
 
async def parse_archive_order(archive_path: str, order_dir: str) -> dict:
    return await asyncio.to_thread(_parse_archive_sync, archive_path, order_dir)
 
 
async def parse_zip_order(archive_path: str, order_dir: str, lang: str = "ru") -> dict:
    """Алиас для совместимости с workflow.py"""
    return await parse_archive_order(archive_path, order_dir)
 