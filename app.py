import html
import json
import random
import re
import sqlite3
from datetime import datetime, timedelta
from urllib.parse import quote
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

if "lang" not in st.session_state:
    st.session_state.lang = "ar"

st.set_page_config(
    page_title="IT Helpdesk & Maintenance System" if st.session_state.lang == "en" else "نظام إدارة مركز الصيانة والدعم الفني",
    page_icon="🏢",
    layout="centered",
    initial_sidebar_state="collapsed",
)

MANAGER_PIN = "MGR-2026"

conn = sqlite3.connect("enterprise_helpdesk_lena_fix_v1.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        ticket_id TEXT PRIMARY KEY,
        customer_name TEXT,
        reception_staff TEXT,
        customer_phone TEXT,
        device_sn TEXT,
        device_type TEXT,
        brand TEXT,
        device_specs TEXT,
        customer_issue TEXT,
        repaired_text TEXT,
        tech_notes TEXT,
        priority TEXT,
        decision TEXT,
        stage TEXT,
        payment_status TEXT,
        payment_method TEXT,
        ticket_date TEXT,
        technician_name TEXT,
        cost_est TEXT,
        status_history TEXT
    )
""")
conn.commit()

NEW_COLUMNS = {
    "expected_delivery": "''",
    "discount_val": "'0'",
    "vat_included": "'1'",
    "qa_checks": "'[]'",
    "parts_cost": "'0'",
    "labor_cost": "'0'",
}
cursor.execute("PRAGMA table_info(tickets)")
existing_cols = {row[1] for row in cursor.fetchall()}
for col_name, default_sql in NEW_COLUMNS.items():
    if col_name not in existing_cols:
        cursor.execute(f"ALTER TABLE tickets ADD COLUMN {col_name} TEXT DEFAULT {default_sql}")
conn.commit()


COMMON_TRANSLATIONS = {
    "لم يُسجل بعد": "Not logged yet",
    "لم يُسجل عمل الفني بعد": "No technician work logged yet",
    "لم يُحدد بعد": "Not specified yet",
    "نقدي (Cash)": "Cash",
    "مدى (Mada)": "Mada",
    "بطاقة ائتمان / Apple Pay": "Credit Card / Apple Pay",
    "تحويل بنكي": "Bank Transfer",
    "جوال (Smartphone)": "Smartphone",
    "آيباد / جهاز لوحي (iPad / Tablet)": "iPad / Tablet",
    "لابتوب (Laptop)": "Laptop",
    "كمبيوتر مكتبي (Desktop PC)": "Desktop PC",
    "إصلاح عطل / استبدال قطعة": "Part Replacement / Repair",
    "صيانة برمجية ونظام": "OS & Software Fix",
    "صيانة وقائية وتنظيف": "Preventive Maintenance & Cleaning",
    "توصية باستبدال الجهاز": "Device Replacement Recommended",
    "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني.": "Registered at reception pending technical inspection.",
    "فهد المطيري": "Fahad Al-Mutairi",
    "خالد الشمري": "Khaled Al-Shammari",
    "عبدالله الحربي": "Abdullah Al-Harbi",
    "مشاري العتيبي": "Mishari Al-Otaibi",
    "سالم الدوسري": "Salem Al-Dosari",
    "ريما القحطاني": "Reema Al-Qahtani",
    "عمر الزهراني": "Omar Al-Zahrani",
    "لينا الشهري": "Lina Al-Shehri",
}
REVERSE_TRANSLATIONS = {v: k for k, v in COMMON_TRANSLATIONS.items()}


def tr_val(val, lang):
    s = str(val or "")
    if not s:
        return s
    if lang == "en":
        if s in COMMON_TRANSLATIONS:
            return COMMON_TRANSLATIONS[s]
        s = s.replace("سنوات", "yrs").replace("سنة", "yr").replace("HDD تقليدي", "HDD")
        return s
    else:
        if s in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[s]
        return s


def generate_unique_ticket_id():
    while True:
        tid = f"TK-{random.randint(10000, 99999)}"
        cursor.execute("SELECT 1 FROM tickets WHERE ticket_id = ?", (tid,))
        if not cursor.fetchone():
            return tid


def parse_sar_amount(val_str):
    if not val_str:
        return 0.0
    cleaned = re.sub(r"[^\d.]", "", str(val_str).replace(",", ""))
    try:
        return float(cleaned) if cleaned else 0.0
    except ValueError:
        return 0.0


def format_sar(num):
    return f"{num:,.2f} SAR" if num % 1 != 0 else f"{int(num):,} SAR"


def compute_billing_totals(parts_str="0", labor_str="0", discount_str="0", apply_vat=True):
    parts_amt = parse_sar_amount(parts_str)
    labor_amt = parse_sar_amount(labor_str)
    subtotal = round(parts_amt + labor_amt, 2)
    discount = min(parse_sar_amount(discount_str), subtotal)
    net_after_disc = max(0.0, subtotal - discount)
    vat_amt = round(net_after_disc * 0.15, 2) if apply_vat else 0.0
    grand_total = round(net_after_disc + vat_amt, 2)
    return parts_amt, labor_amt, subtotal, discount, vat_amt, grand_total


def normalize_stage(val):
    if val in ["Reception", "الاستقبال"]:
        return "Reception"
    if val in ["Maintenance", "الصيانة"]:
        return "Maintenance"
    if val in ["Billing", "الحساب"]:
        return "Billing"
    return "Reception"


def normalize_payment(val):
    if val in ["Paid", "مدفوع"]:
        return "Paid"
    return "Unpaid"


def is_mobile_or_tablet(dtype_str):
    keywords = ["جوال", "آيباد", "لوحي", "Smartphone", "iPad", "Tablet"]
    return any(k in (dtype_str or "") for k in keywords)


def append_history(existing_json, actor_stage, summary_text):
    try:
        items = json.loads(existing_json) if existing_json else []
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    items.append(f"[{stamp}] {actor_stage}: {summary_text}")
    return json.dumps(items, ensure_ascii=False)


def parse_history(raw_json):
    try:
        items = json.loads(raw_json) if raw_json else []
        return items if isinstance(items, list) else []
    except Exception:
        return []


def build_whatsapp_url(phone_str, message_text):
    digits = re.sub(r"\D", "", str(phone_str or ""))
    if digits.startswith("05") and len(digits) == 10:
        digits = "966" + digits[1:]
    elif digits.startswith("5") and len(digits) == 9:
        digits = "966" + digits
    encoded = quote(message_text)
    if digits:
        return f"https://wa.me/{digits}?text={encoded}"
    return f"https://wa.me/?text={encoded}"


def render_whatsapp_button(label_txt, wa_url):
    if hasattr(st, "link_button"):
        st.link_button(label_txt, wa_url, use_container_width=True)
    else:
        st.markdown(
            f'<a href="{html.escape(wa_url)}" target="_blank" style="display:block;text-align:center;'
            f'background:#25D366;color:#ffffff;padding:10px 16px;border-radius:10px;font-weight:700;'
            f'text-decoration:none;">{html.escape(label_txt)}</a>',
            unsafe_allow_html=True,
        )


def get_delivery_state(exp_date_str, pay_code="Unpaid"):
    if pay_code == "Paid" or not exp_date_str:
        return "done"
    try:
        exp_dt = datetime.strptime(str(exp_date_str).strip()[:10], "%Y-%m-%d").date()
        today = datetime.now().date()
        if exp_dt < today:
            return "overdue"
        if exp_dt == today:
            return "today"
        return "ontime"
    except Exception:
        return "ontime"


def render_unified_document_card(
    row_dict,
    stage_label,
    is_rtl,
    mode="tracking",
    pay_label="",
    method_label="",
    final_amount="",
    is_paid=False,
    parts_str="",
    labor_str="",
    discount_str="",
    vat_str="",
):
    direction = "rtl" if is_rtl else "ltr"
    lang = "ar" if is_rtl else "en"
    e = html.escape
    delivery_txt = str(row_dict.get("expected_delivery") or "-")

    lbl_tid = "رقم التذكرة:" if is_rtl else "Ticket ID:"
    lbl_date = "التاريخ:" if is_rtl else "Date:"
    lbl_cust = "العميل" if is_rtl else "Customer"
    lbl_mob = "الجوال" if is_rtl else "Mobile"
    lbl_dev = "الجهاز" if is_rtl else "Device"
    lbl_specs = "مواصفات الجهاز" if is_rtl else "Device Specs"
    lbl_issue_hdr = "⚠️ مشكلة الجهاز" if is_rtl else "⚠️ Reported Device Issue"
    lbl_print = "🖨️ طباعة" if is_rtl else "🖨️ Print"

    cust_v = tr_val(row_dict.get("customer_name", "-"), lang)
    staff_v = tr_val(row_dict.get("reception_staff", "-"), lang)
    tech_v = tr_val(row_dict.get("technician_name", "-"), lang)
    dtype_v = tr_val(row_dict.get("device_type", "-"), lang)
    brand_v = tr_val(row_dict.get("brand", "-"), lang)
    specs_v = tr_val(row_dict.get("device_specs", "-"), lang)
    issue_v = tr_val(row_dict.get("customer_issue", "-"), lang)
    rep_v = tr_val(row_dict.get("repaired_text", "-"), lang)
    method_v = tr_val(method_label, lang)

    if mode == "billing":
        doc_title = "فاتورة الصيانة والدفع الضريبية" if is_rtl else "Service Tax Invoice"
        badge_bg = "#dcfce7" if is_paid else "#fef3c7"
        badge_fg = "#15803d" if is_paid else "#b45309"
        badge_border = "#86efac" if is_paid else "#fcd34d"
        badge_text = str(pay_label)
        lbl_tech = "الفني" if is_rtl else "Technician"
        lbl_work_hdr = "✅ ما عمله الفني" if is_rtl else "✅ Technician Work Done"
        lbl_parts = "قطع الغيار:" if is_rtl else "Parts:"
        lbl_labor = "أجور الصيانة:" if is_rtl else "Labor:"
        lbl_disc = "الخصم:" if is_rtl else "Discount:"
        lbl_vat = "ضريبة (15%):" if is_rtl else "VAT (15%):"
        lbl_method = "طريقة الدفع:" if is_rtl else "Payment Method:"
        lbl_dept = "القسم:" if is_rtl else "Department:"
        lbl_warranty = "ضمان الصيانة: <strong>30 يوم</strong>" if is_rtl else "Service Warranty: <strong>30 Days</strong>"
        lbl_grand = "الإجمالي المستحق" if is_rtl else "Grand Total"

        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">{lbl_tech}</span>'
            f'<strong style="color:#1e1b4b;">{e(tech_v)}</strong></div>'
        )
        work_section = (
            f'<div style="margin-bottom:12px;">'
            f'<div style="font-weight:700;color:#065f46;font-size:12.5px;margin-bottom:5px;">{lbl_work_hdr}</div>'
            f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-inline-start:4px solid #10b981;padding:10px 12px;border-radius:10px;font-size:13px;color:#064e3b;">'
            f'{e(rep_v)}</div>'
            f'</div>'
        )
        tax_breakdown_html = ""
        if parts_str or labor_str:
            tax_breakdown_html = (
                f'<div style="display:flex;justify-content:space-between;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin-bottom:10px;font-size:11.5px;color:#334155;flex-wrap:wrap;gap:6px;">'
                f'<span>{lbl_parts} <strong>{e(parts_str or "0 SAR")}</strong></span>'
                f'<span>{lbl_labor} <strong>{e(labor_str or "0 SAR")}</strong></span>'
                f'<span>{lbl_disc} <strong>{e(discount_str or "0 SAR")}</strong></span>'
                f'<span>{lbl_vat} <strong>{e(vat_str or "0 SAR")}</strong></span>'
                f'</div>'
            )

        footer_html = (
            f'{tax_breakdown_html}'
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{lbl_method} <strong style="color:#e0e7ff;">{e(method_v)}</strong></div>'
            f'<div style="color:#c7d2fe;">{lbl_dept} <strong>{e(str(stage_label))}</strong> &nbsp;|&nbsp; {lbl_warranty}</div>'
            f'</div>'
            f'<div style="text-align:end;background:rgba(255,255,255,0.12);padding:7px 14px;border-radius:10px;border:1px solid rgba(255,255,255,0.2);">'
            f'<div style="font-size:11px;color:#c7d2fe;">{lbl_grand}</div>'
            f'<div style="font-size:19px;font-weight:800;color:#ffffff;">{e(str(final_amount))}</div>'
            f'</div>'
            f'</div>'
        )
        card_height = 575
    else:
        doc_title = "إيصال استلام ومتابعة الجهاز" if is_rtl else "Device Intake & Tracking Receipt"
        badge_bg = "#eef2ff"
        badge_fg = "#4338ca"
        badge_border = "#c7d2fe"
        badge_text = str(stage_label)
        lbl_staff = "موظف الاستقبال" if is_rtl else "Receptionist"
        lbl_exp_del = "التسليم المتوقع:" if is_rtl else "Expected Delivery:"
        lbl_stage_track = "حالة المتابعة:" if is_rtl else "Current Stage:"
        lbl_ver_code = "رمز التحقق:" if is_rtl else "Verification Code:"

        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">{lbl_staff}</span>'
            f'<strong style="color:#1e1b4b;">{e(staff_v)}</strong></div>'
        )
        work_section = ""
        footer_html = (
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{lbl_exp_del} <strong style="color:#a5f3fc;">{e(delivery_txt)}</strong></div>'
            f'<div style="color:#c7d2fe;">{lbl_stage_track} <strong>{e(str(stage_label))}</strong></div>'
            f'</div>'
            f'<div style="text-align:end;font-size:11.5px;color:#e0e7ff;background:rgba(255,255,255,0.1);padding:6px 12px;border-radius:8px;">'
            f'{lbl_ver_code} <strong>{e(str(row_dict.get("ticket_id", "-")))}-VER</strong>'
            f'</div>'
            f'</div>'
        )
        card_height = 460

    card_html = (
        f'<style>'
        f'@import url("https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap");'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:#ffffff; color:#0f172a; font-family:"Cairo","Plus Jakarta Sans",Segoe UI,Tahoma,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:\'Cairo\',\'Plus Jakarta Sans\',Segoe UI,Tahoma,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:18px 20px;color:#0f172a;box-shadow:0 8px 24px rgba(30,27,75,0.08);">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:11px;margin-bottom:12px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:17.5px;font-weight:800;color:#1e1b4b;">{e(doc_title)}</div>'
        f'<div style="font-size:12px;color:#475569;margin-top:2px;">{lbl_tid} <strong style="color:#4f46e5;">{e(str(row_dict.get("ticket_id", "-")))}</strong> &nbsp;|&nbsp; {lbl_date} <strong>{e(str(row_dict.get("ticket_date", "-")))}</strong></div>'
        f'</div>'
        f'<span style="background:{badge_bg};color:{badge_fg};border:1px solid {badge_border};padding:5px 14px;border-radius:999px;font-weight:700;font-size:12px;">{e(badge_text)}</span>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(2,minmax(140px,1fr));gap:8px;background:#f8fafc;border:1px solid #e2e8f0;padding:11px;border-radius:12px;margin-bottom:12px;font-size:12px;">'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{lbl_cust}</span><strong style="color:#1e1b4b;">{e(cust_v)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{lbl_mob}</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("customer_phone", "-")))}</strong></div>'
        f'{third_cell}'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{lbl_dev}</span><strong style="color:#1e1b4b;">{e(dtype_v)} - {e(brand_v)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">S/N / IMEI</span><strong style="color:#4338ca;">{e(str(row_dict.get("device_sn", "-")))}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{lbl_specs}</span><strong style="color:#1e1b4b;">{e(specs_v)}</strong></div>'
        f'</div>'
        f'<div style="margin-bottom:10px;">'
        f'<div style="font-weight:700;color:#b45309;font-size:12.5px;margin-bottom:4px;">{lbl_issue_hdr}</div>'
        f'<div style="background:#fffbeb;border:1px solid #fde68a;border-inline-start:4px solid #f59e0b;padding:9px 12px;border-radius:10px;font-size:12.5px;color:#78350f;">{e(issue_v)}</div>'
        f'</div>'
        f'{work_section}'
        f'{footer_html}'
        f'<div class="no-print" style="margin-top:12px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);color:#ffffff;border:none;padding:9px 26px;border-radius:10px;font-family:\'Cairo\',sans-serif;font-weight:700;cursor:pointer;font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">{lbl_print}</button>'
        f'</div>'
        f'</div>'
    )
    components.html(card_html, height=card_height, scrolling=True)


def render_all_customers_single_invoice(df_src, is_rtl):
    direction = "rtl" if is_rtl else "ltr"
    lang = "ar" if is_rtl else "en"
    e = html.escape
    today_str = datetime.now().strftime("%Y-%m-%d")

    total_rev = sum(parse_sar_amount(x) for x in df_src["cost_est"]) if not df_src.empty else 0.0
    paid_rev = (
        sum(parse_sar_amount(r["cost_est"]) for _, r in df_src.iterrows() if r.get("pay_code") == "Paid")
        if not df_src.empty else 0.0
    )
    total_parts = sum(parse_sar_amount(x) for x in df_src["parts_cost"]) if not df_src.empty else 0.0

    empty_msg = "لا توجد بيانات عملاء مسجلة حالياً." if is_rtl else "No customer records found yet."
    rep_title = "التقرير المالي وفاتورة الإدارة الموحدة" if is_rtl else "Master Financial Report & All-Customers Invoice"
    lbl_date = "التاريخ:" if is_rtl else "Date:"
    lbl_total_rec = "إجمالي السجلات:" if is_rtl else "Total Records:"
    lbl_tot_billed = "إجمالي الفواتير:" if is_rtl else "Total Billed:"
    lbl_collected = "المحصّل فعلياً:" if is_rtl else "Collected Revenue:"
    lbl_parts_c = "تكلفة القطع:" if is_rtl else "Parts Cost:"
    lbl_net_p = "صافي الربح المحصّل:" if is_rtl else "Collected Net Profit:"
    lbl_print = "🖨️ طباعة" if is_rtl else "🖨️ Print"

    if df_src.empty:
        body_items = (
            f'<div style="padding:16px;text-align:center;color:#64748b;font-size:13.5px;">'
            f'{empty_msg}'
            f'</div>'
        )
    else:
        blocks = []
        for idx, (_, r) in enumerate(df_src.iterrows(), start=1):
            cust_n = tr_val(r.get("customer_name", "-"), lang)
            staff_n = tr_val(r.get("reception_staff", "-"), lang)
            tech_n = tr_val(r.get("technician_name", "-"), lang)
            dtype_n = tr_val(r.get("device_type", "-"), lang)
            brand_n = tr_val(r.get("brand", "-"), lang)
            specs_n = tr_val(r.get("device_specs", "-"), lang)
            issue_n = tr_val(r.get("customer_issue", "-"), lang)
            rep_n = tr_val(r.get("repaired_text", "-"), lang)
            meth_n = tr_val(r.get("payment_method", "-"), lang)

            if is_rtl:
                line_1 = f"{idx}. العميل: {e(cust_n)} &nbsp;|&nbsp; <span style='color:#4f46e5;'>{e(str(r.get('ticket_id', '-')))}</span>"
                details_html = (
                    f'<strong>الجوال:</strong> {e(str(r.get("customer_phone", "-")))} &nbsp;|&nbsp; '
                    f'<strong>الاستقبال:</strong> {e(staff_n)} &nbsp;|&nbsp; '
                    f'<strong>الفني:</strong> {e(tech_n)}<br>'
                    f'<strong>الجهاز:</strong> {e(dtype_n)} - {e(brand_n)} &nbsp;|&nbsp; '
                    f'<strong>S/N:</strong> {e(str(r.get("device_sn", "-")))} &nbsp;|&nbsp; '
                    f'<strong>المواصفات:</strong> {e(specs_n)}<br>'
                    f'<strong>مشكلة الجهاز:</strong> {e(issue_n)}<br>'
                    f'<strong>ما عمله الفني:</strong> {e(rep_n)}<br>'
                    f'<strong>الدفع:</strong> <span style="color:#065f46;font-weight:700;">{e(str(r.get("pay_disp", "-")))}</span> ({e(meth_n)}) &nbsp;|&nbsp; '
                    f'<strong>القطع:</strong> {e(format_sar(parse_sar_amount(r.get("parts_cost"))))} &nbsp;|&nbsp; '
                    f'<strong>الإجمالي:</strong> <span style="color:#4338ca;font-weight:800;">{e(str(r.get("cost_est", "-")))}</span>'
                )
            else:
                line_1 = f"{idx}. Customer: {e(cust_n)} &nbsp;|&nbsp; <span style='color:#4f46e5;'>{e(str(r.get('ticket_id', '-')))}</span>"
                details_html = (
                    f'<strong>Mobile:</strong> {e(str(r.get("customer_phone", "-")))} &nbsp;|&nbsp; '
                    f'<strong>Receptionist:</strong> {e(staff_n)} &nbsp;|&nbsp; '
                    f'<strong>Technician:</strong> {e(tech_n)}<br>'
                    f'<strong>Device:</strong> {e(dtype_n)} - {e(brand_n)} &nbsp;|&nbsp; '
                    f'<strong>S/N:</strong> {e(str(r.get("device_sn", "-")))} &nbsp;|&nbsp; '
                    f'<strong>Specs:</strong> {e(specs_n)}<br>'
                    f'<strong>Reported Issue:</strong> {e(issue_n)}<br>'
                    f'<strong>Technician Work:</strong> {e(rep_n)}<br>'
                    f'<strong>Payment:</strong> <span style="color:#065f46;font-weight:700;">{e(str(r.get("pay_disp", "-")))}</span> ({e(meth_n)}) &nbsp;|&nbsp; '
                    f'<strong>Parts:</strong> {e(format_sar(parse_sar_amount(r.get("parts_cost"))))} &nbsp;|&nbsp; '
                    f'<strong>Total:</strong> <span style="color:#4338ca;font-weight:800;">{e(str(r.get("cost_est", "-")))}</span>'
                )

            blocks.append(
                f'<div style="border:1px solid #e2e8f0;border-inline-start:4px solid #4f46e5;background:#f8fafc;border-radius:12px;padding:12px 14px;margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:7px;border-bottom:1px solid #e2e8f0;padding-bottom:6px;">'
                f'<span style="font-weight:800;color:#1e1b4b;font-size:13.5px;">{line_1}</span>'
                f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:2px 11px;border-radius:999px;font-size:11.5px;font-weight:700;">{e(str(r.get("stage_disp", "-")))}</span>'
                f'</div>'
                f'<div style="font-size:12px;color:#1e293b;line-height:1.75;">{details_html}</div>'
                f'</div>'
            )
        body_items = "".join(blocks)

    card_html = (
        f'<style>'
        f'@import url("https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap");'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:#ffffff; color:#0f172a; font-family:"Cairo","Plus Jakarta Sans",Segoe UI,Tahoma,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:\'Cairo\',\'Plus Jakarta Sans\',Segoe UI,Tahoma,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:20px;color:#0f172a;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:12px;margin-bottom:14px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:18px;font-weight:800;color:#1e1b4b;">{e(rep_title)}</div>'
        f'<div style="font-size:12.5px;color:#475569;margin-top:2px;">{lbl_date} <strong>{e(today_str)}</strong></div>'
        f'</div>'
        f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:5px 14px;border-radius:999px;font-weight