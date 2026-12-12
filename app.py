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

st.set_page_config(
    page_title="نظام إدارة مركز الصيانة والدعم الفني",
    page_icon="🏢",
    layout="centered",
    initial_sidebar_state="collapsed",
)

MANAGER_PIN = "MGR-2026"

TECH_OPTIONS = [
    "فهد المطيري",
    "خالد الشمري",
    "عبدالله الحربي",
    "مشاري العتيبي",
    "فني آخر (اكتب الاسم)",
]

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
    e = html.escape
    delivery_txt = str(row_dict.get("expected_delivery") or "-")

    if mode == "billing":
        doc_title = "فاتورة الصيانة والدفع الضريبية / Service Tax Invoice"
        badge_bg = "#dcfce7" if is_paid else "#fef3c7"
        badge_fg = "#15803d" if is_paid else "#b45309"
        badge_border = "#86efac" if is_paid else "#fcd34d"
        badge_text = str(pay_label)
        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">الفني / Technician</span>'
            f'<strong style="color:#1e1b4b;">{e(str(row_dict.get("technician_name", "-")))}</strong></div>'
        )
        work_section = (
            f'<div style="margin-bottom:12px;">'
            f'<div style="font-weight:700;color:#065f46;font-size:12.5px;margin-bottom:5px;">✅ ما عمله الفني / Technician Work Done</div>'
            f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-inline-start:4px solid #10b981;padding:10px 12px;border-radius:10px;font-size:13px;color:#064e3b;">'
            f'{e(str(row_dict.get("repaired_text", "-")))}</div>'
            f'</div>'
        )
        tax_breakdown_html = ""
        if parts_str or labor_str:
            tax_breakdown_html = (
                f'<div style="display:flex;justify-content:space-between;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin-bottom:10px;font-size:11.5px;color:#334155;flex-wrap:wrap;gap:6px;">'
                f'<span>قطع الغيار: <strong>{e(parts_str or "0 SAR")}</strong></span>'
                f'<span>أجور الصيانة: <strong>{e(labor_str or "0 SAR")}</strong></span>'
                f'<span>الخصم: <strong>{e(discount_str or "0 SAR")}</strong></span>'
                f'<span>ضريبة (15%): <strong>{e(vat_str or "0 SAR")}</strong></span>'
                f'</div>'
            )

        footer_html = (
            f'{tax_breakdown_html}'
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>طريقة الدفع / Method: <strong style="color:#e0e7ff;">{e(str(method_label))}</strong></div>'
            f'<div style="color:#c7d2fe;">القسم: <strong>{e(str(stage_label))}</strong> &nbsp;|&nbsp; ضمان الصيانة: <strong>30 يوم</strong></div>'
            f'</div>'
            f'<div style="text-align:end;background:rgba(255,255,255,0.12);padding:7px 14px;border-radius:10px;border:1px solid rgba(255,255,255,0.2);">'
            f'<div style="font-size:11px;color:#c7d2fe;">الإجمالي المستحق / Grand Total</div>'
            f'<div style="font-size:19px;font-weight:800;color:#ffffff;">{e(str(final_amount))}</div>'
            f'</div>'
            f'</div>'
        )
        card_height = 575
    else:
        doc_title = "إيصال استلام ومتابعة الجهاز / Tracking Receipt"
        badge_bg = "#eef2ff"
        badge_fg = "#4338ca"
        badge_border = "#c7d2fe"
        badge_text = str(stage_label)
        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">موظف الاستقبال / Staff</span>'
            f'<strong style="color:#1e1b4b;">{e(str(row_dict.get("reception_staff", "-")))}</strong></div>'
        )
        work_section = ""
        footer_html = (
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>التسليم المتوقع / Expected Delivery: <strong style="color:#a5f3fc;">{e(delivery_txt)}</strong></div>'
            f'<div style="color:#c7d2fe;">حالة المتابعة / Stage: <strong>{e(str(stage_label))}</strong></div>'
            f'</div>'
            f'<div style="text-align:end;font-size:11.5px;color:#e0e7ff;background:rgba(255,255,255,0.1);padding:6px 12px;border-radius:8px;">'
            f'رمز التحقق: <strong>{e(str(row_dict.get("ticket_id", "-")))}-VER</strong>'
            f'</div>'
            f'</div>'
        )
        card_height = 460

    card_html = (
        f'<style>'
        f'@import url("https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap");'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:#ffffff; color:#0f172a; font-family:"Cairo",Segoe UI,Tahoma,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:\'Cairo\',Segoe UI,Tahoma,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:18px 20px;color:#0f172a;box-shadow:0 8px 24px rgba(30,27,75,0.08);">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:11px;margin-bottom:12px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:17.5px;font-weight:800;color:#1e1b4b;">{e(doc_title)}</div>'
        f'<div style="font-size:12px;color:#475569;margin-top:2px;">رقم التذكرة: <strong style="color:#4f46e5;">{e(str(row_dict.get("ticket_id", "-")))}</strong> &nbsp;|&nbsp; التاريخ: <strong>{e(str(row_dict.get("ticket_date", "-")))}</strong></div>'
        f'</div>'
        f'<span style="background:{badge_bg};color:{badge_fg};border:1px solid {badge_border};padding:5px 14px;border-radius:999px;font-weight:700;font-size:12px;">{e(badge_text)}</span>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(2,minmax(140px,1fr));gap:8px;background:#f8fafc;border:1px solid #e2e8f0;padding:11px;border-radius:12px;margin-bottom:12px;font-size:12px;">'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">العميل / Customer</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("customer_name", "-")))}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">الجوال / Mobile</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("customer_phone", "-")))}</strong></div>'
        f'{third_cell}'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">الجهاز / Device</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("device_type", "-")))} - {e(str(row_dict.get("brand", "-")))}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">S/N / IMEI</span><strong style="color:#4338ca;">{e(str(row_dict.get("device_sn", "-")))}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">مواصفات الجهاز / Specs</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("device_specs", "-")))}</strong></div>'
        f'</div>'
        f'<div style="margin-bottom:10px;">'
        f'<div style="font-weight:700;color:#b45309;font-size:12.5px;margin-bottom:4px;">⚠️ مشكلة الجهاز / Reported Issue</div>'
        f'<div style="background:#fffbeb;border:1px solid #fde68a;border-inline-start:4px solid #f59e0b;padding:9px 12px;border-radius:10px;font-size:12.5px;color:#78350f;">{e(str(row_dict.get("customer_issue", "-")))}</div>'
        f'</div>'
        f'{work_section}'
        f'{footer_html}'
        f'<div class="no-print" style="margin-top:12px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);color:#ffffff;border:none;padding:9px 26px;border-radius:10px;font-family:\'Cairo\',sans-serif;font-weight:700;cursor:pointer;font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">🖨️ طباعة / Print</button>'
        f'</div>'
        f'</div>'
    )
    components.html(card_html, height=card_height, scrolling=True)


def render_all_customers_single_invoice(df_src, is_rtl):
    direction = "rtl" if is_rtl else "ltr"
    e = html.escape
    today_str = datetime.now().strftime("%Y-%m-%d")

    total_rev = sum(parse_sar_amount(x) for x in df_src["cost_est"]) if not df_src.empty else 0.0
    paid_rev = (
        sum(parse_sar_amount(r["cost_est"]) for _, r in df_src.iterrows() if r.get("pay_code") == "Paid")
        if not df_src.empty else 0.0
    )
    total_parts = sum(parse_sar_amount(x) for x in df_src["parts_cost"]) if not df_src.empty else 0.0

    if df_src.empty:
        body_items = (
            f'<div style="padding:16px;text-align:center;color:#64748b;font-size:13.5px;">'
            f'لا توجد بيانات عملاء مسجلة حالياً.'
            f'</div>'
        )
    else:
        blocks = []
        for idx, (_, r) in enumerate(df_src.iterrows(), start=1):
            blocks.append(
                f'<div style="border:1px solid #e2e8f0;border-inline-start:4px solid #4f46e5;background:#f8fafc;border-radius:12px;padding:12px 14px;margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:7px;border-bottom:1px solid #e2e8f0;padding-bottom:6px;">'
                f'<span style="font-weight:800;color:#1e1b4b;font-size:13.5px;">{idx}. العميل: {e(str(r.get("customer_name", "-")))} &nbsp;|&nbsp; <span style="color:#4f46e5;">{e(str(r.get("ticket_id", "-")))}</span></span>'
                f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:2px 11px;border-radius:999px;font-size:11.5px;font-weight:700;">{e(str(r.get("stage_disp", "-")))}</span>'
                f'</div>'
                f'<div style="font-size:12px;color:#1e293b;line-height:1.75;">'
                f'<strong>الجوال:</strong> {e(str(r.get("customer_phone", "-")))} &nbsp;|&nbsp; '
                f'<strong>الاستقبال:</strong> {e(str(r.get("reception_staff", "-")))} &nbsp;|&nbsp; '
                f'<strong>الفني:</strong> {e(str(r.get("technician_name", "-")))}<br>'
                f'<strong>الجهاز:</strong> {e(str(r.get("device_type", "-")))} - {e(str(r.get("brand", "-")))} &nbsp;|&nbsp; '
                f'<strong>S/N:</strong> {e(str(r.get("device_sn", "-")))} &nbsp;|&nbsp; '
                f'<strong>المواصفات:</strong> {e(str(r.get("device_specs", "-")))}<br>'
                f'<strong>مشكلة الجهاز:</strong> {e(str(r.get("customer_issue", "-")))}<br>'
                f'<strong>ما عمله الفني:</strong> {e(str(r.get("repaired_text", "-")))}<br>'
                f'<strong>الدفع:</strong> <span style="color:#065f46;font-weight:700;">{e(str(r.get("pay_disp", "-")))}</span> ({e(str(r.get("payment_method", "-")))}) &nbsp;|&nbsp; '
                f'<strong>القطع:</strong> {e(format_sar(parse_sar_amount(r.get("parts_cost"))))} &nbsp;|&nbsp; '
                f'<strong>الإجمالي:</strong> <span style="color:#4338ca;font-weight:800;">{e(str(r.get("cost_est", "-")))}</span>'
                f'</div>'
                f'</div>'
            )
        body_items = "".join(blocks)

    card_html = (
        f'<style>'
        f'@import url("https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap");'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:#ffffff; color:#0f172a; font-family:"Cairo",Segoe UI,Tahoma,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:\'Cairo\',Segoe UI,Tahoma,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:20px;color:#0f172a;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:12px;margin-bottom:14px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:18px;font-weight:800;color:#1e1b4b;">التقرير المالي وفاتورة الإدارة الموحدة / Master Financial Report</div>'
        f'<div style="font-size:12.5px;color:#475569;margin-top:2px;">التاريخ: <strong>{e(today_str)}</strong></div>'
        f'</div>'
        f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:5px 14px;border-radius:999px;font-weight:700;font-size:12.5px;">إجمالي السجلات: {len(df_src)}</span>'
        f'</div>'
        f'{body_items}'
        f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:13px 16px;border-radius:12px;margin-top:12px;font-size:12px;flex-wrap:wrap;gap:8px;">'
        f'<span>إجمالي الفواتير: <strong>{e(format_sar(total_rev))}</strong></span>'
        f'<span>المحصّل فعلياً: <strong style="color:#86efac;">{e(format_sar(paid_rev))}</strong></span>'
        f'<span>تكلفة القطع: <strong style="color:#fca5a5;">{e(format_sar(total_parts))}</strong></span>'
        f'<span>صافي الربح المحصّل: <strong style="color:#fde68a;">{e(format_sar(max(0.0, paid_rev - total_parts)))}</strong></span>'
        f'</div>'
        f'<div class="no-print" style="margin-top:14px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);color:#ffffff;border:none;padding:10px 26px;border-radius:10px;font-family:\'Cairo\',sans-serif;font-weight:700;cursor:pointer;font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">🖨️ طباعة / Print</button>'
        f'</div>'
        f'</div>'
    )
    dynamic_h = min(840, max(340, 235 + len(df_src) * 165))
    components.html(card_html, height=dynamic_h, scrolling=True)


DEVICE_BRANDS = {
    "ar": {
        "جوال (Smartphone)": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "أخرى"
        ],
        "آيباد / جهاز لوحي (iPad / Tablet)": [
            "Apple (iPad)", "Samsung (Galaxy Tab)", "Huawei (MatePad)",
            "Lenovo", "Xiaomi", "Microsoft (Surface)", "أخرى"
        ],
        "لابتوب (Laptop)": [
            "Apple (MacBook)", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft (Surface)", "Huawei", "Toshiba", "أخرى"
        ],
        "كمبيوتر مكتبي (Desktop PC)": [
            "Dell", "HP", "Lenovo", "Apple (iMac / Mac Mini)",
            "Asus", "Acer", "MSI", "Gigabyte", "تجميع خاص (Custom PC)", "أخرى"
        ],
    },
    "en": {
        "Smartphone": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "Other"
        ],
        "iPad / Tablet": [
            "Apple (iPad)", "Samsung (Galaxy Tab)", "Huawei (MatePad)",
            "Lenovo", "Xiaomi", "Microsoft (Surface)", "Other"
        ],
        "Laptop": [
            "Apple (MacBook)", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft (Surface)", "Huawei", "Toshiba", "Other"
        ],
        "Desktop PC": [
            "Dell", "HP", "Lenovo", "Apple (iMac / Mac Mini)",
            "Asus", "Acer", "MSI", "Gigabyte", "Custom PC", "Other"
        ],
    },
}


def load_demo_data():
    today_date = datetime.now().date()
    sample_tickets = [
        (
            "TK-40101", "ريما القحطاني", "سالم الدوسري", "0501122334", "SN-IP-77412",
            "جوال (Smartphone)", "Apple",
            "256 GB | iOS / iPadOS | 2 سنة",
            "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.",
            "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.",
            "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.",
            "", "إصلاح عطل / استبدال قطعة", "Billing", "Paid", "مدى (Mada)",
            str(today_date - timedelta(days=2)), "فهد المطيري", "287.50 SAR",
            append_history(
                append_history(
                    append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
                    "الصيانة",
                    "تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة."
                ),
                "الحساب",
                "تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية."
            ),
            str(today_date - timedelta(days=1)), "0", "1",
            json.dumps(["فحص الشحن والبطارية", "اختبار الكاميرا والصوت", "اختبار الشبكة والواي فاي"], ensure_ascii=False),
            "170", "80"
        ),
        (
            "TK-40102", "عمر الزهراني", "سالم الدوسري", "0559988776", "SN-HP-61904",
            "لابتوب (Laptop)", "HP",
            "8 GB | SATA SSD | 2 سنة",
            "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.",
            "لم يُسجل بعد",
            "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.",
            "", "صيانة برمجية ونظام", "Maintenance", "Unpaid", "لم يُحدد بعد",
            str(today_date - timedelta(days=1)), "خالد الشمري", "90 SAR",
            append_history(
                append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
                "الصيانة",
                "الجهاز قيد الفحص الفني."
            ),
            str(today_date + timedelta(days=1)), "0", "1", "[]",
            "0", "90"
        ),
        (
            "TK-40103", "لينا الشهري", "سالم الدوسري", "0544433221", "SN-LN-48290",
            "كمبيوتر مكتبي (Desktop PC)", "Lenovo",
            "8 GB | HDD تقليدي | 8 سنوات",
            "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.",
            "لم يُسجل بعد",
            "تم فحص القرص الميكانيكي (Bad Sectors) ويوصى بالترقية إلى SSD.",
            "", "توصية باستبدال الجهاز", "Maintenance", "Unpaid", "لم يُحدد بعد",
            str(today_date - timedelta(days=3)), "عبدالله الحربي", "350 SAR",
            append_history(
                append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
                "الصيانة",
                "تم تحويل التذكرة إلى قسم الصيانة للفحص."
            ),
            str(today_date - timedelta(days=1)), "0", "1", "[]",
            "250", "100"
        ),
    ]
    cursor.executemany(
        """INSERT OR IGNORE INTO tickets (
            ticket_id, customer_name, reception_staff, customer_phone, device_sn,
            device_type, brand, device_specs, customer_issue, repaired_text,
            tech_notes, priority, decision, stage, payment_status, payment_method,
            ticket_date, technician_name, cost_est, status_history,
            expected_delivery, discount_val, vat_included, qa_checks,
            parts_cost, labor_cost
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sample_tickets
    )
    conn.commit()


TEXTS = {
    "ar": {
        "dir": "rtl",
        "align": "right",
        "banner_badge": "نظام إدارة العمليات والفوترة الضريبية • الإصدار الذكي",
        "banner_title": "🏢 نظام إدارة مركز الصيانة والدعم الفني",
        "banner_sub": "إدارة متكاملة للتذاكر، فحص الجودة (QA)، والفواتير الضريبية الموحدة",
        "depts": ["الاستقبال", "الصيانة", "الحساب", "المدير", "نبذة عن الموقع"],
        "dept_tabs": ["🛎️ الاستقبال", "🔧 الصيانة", "💳 الحساب", "🔐 المدير", "📌 نبذة عن الموقع"],
        "stage_lbl": {
            "Reception": "الاستقبال",
            "Maintenance": "الصيانة",
            "Billing": "الحساب",
        },
        "stage_opts": ["الاستقبال", "الصيانة", "الحساب"],
        "pay_lbl": {
            "Unpaid": "غير مدفوع",
            "Paid": "مدفوع",
        },
        "pay_methods": ["نقدي (Cash)", "مدى (Mada)", "بطاقة ائتمان / Apple Pay", "تحويل بنكي"],
        "active_ticket_bar": "التذكرة النشطة: <span class='pill-id'>{tid}</span> &nbsp;|&nbsp; العميل: <strong>{cust}</strong> &nbsp;|&nbsp; الجهاز: <strong>{dev}</strong> &nbsp;|&nbsp; القسم: <strong>{stage}</strong> &nbsp;|&nbsp; الدفع: <strong>{pay}</strong>",
        "rec_title": "🛎️ قسم الاستقبال — تسجيل العميل ومواصفات الجهاز وإيصال المتابعة",
        "rec_caption": "توثيق سريع لبيانات العميل ومواصفات الجهاز وموعد التسليم المتوقع مع كشف تلقائي للعملاء المتكررين.",
        "new_tid_msg": "**رقم التذكرة والفاتورة المخصص:** `{tid}`",
        "cust_name": "اسم العميل",
        "rec_staff": "اسم موظف الاستقبال",
        "mobile": "رقم الجوال",
        "sn": "الرقم التسلسلي / IMEI",
        "returning_cust_alert": "⭐ **عميل مسجل مسبقاً!** لدى هذا العميل/الجهاز **{cnt}** تذكرة سابقة في النظام.",
        "returning_hist_title": "📜 عرض سجل الزيارات السابقة للعميل",
        "dev_type": "نوع الجهاز",
        "brand": "الشركة المصنعة",
        "rec_specs_sec": "#### 📱 مواصفات الجهاز",
        "age_lbl": "عمر الجهاز (بالسنوات)",
        "ram_lbl": "الذاكرة (RAM)",
        "stor_lbl": "التخزين",
        "stor_opts_pc": ["HDD تقليدي", "SATA SSD", "NVMe M.2 SSD"],
        "cap_lbl_mob": "السعة التخزينية",
        "cap_opts_mob": ["64 GB", "128 GB", "256 GB", "512 GB", "1 TB"],
        "os_lbl_mob": "نظام التشغيل",
        "os_opts_mob": ["iOS / iPadOS", "Android", "HarmonyOS", "Windows"],
        "rec_date": "تاريخ الاستقبال",
        "exp_delivery_lbl": "موعد التسليم المتوقع",
        "quick_issues_lbl": "اختيار سريع للأعطال الشائعة (يُضاف للوصف تلقائياً):",
        "quick_issues_opts": [
            "كسر في الشاشة / اللمس",
            "ضعف أو تلف البطارية",
            "عطل في منفذ الشحن",
            "بطء النظام / فورمات وبرمجة",
            "ارتفاع الحرارة وتنظيف داخلي",
            "الجهاز لا يعمل نهائياً",
        ],
        "init_note": "وصف المشكلة من العميل عند الاستقبال:",
        "init_note_ph": "اكتب تفاصيل العطل أو أي ملاحظات ظاهرية على هيكل الجهاز...",
        "go_maint": "نقل التذكرة بنفس الرقم إلى قسم الصيانة بعد الحفظ",
        "assign_tech_lbl": "تعيين فني الصيانة عند النقل للصيانة:",
        "custom_tech_lbl": "اكتب اسم فني الصيانة:",
        "save_rec_btn": "📥 حفظ التذكرة وإصدار إيصال المتابعة",
        "default_rec_note": "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني.",
        "saved_rec_msg": "✅ تم حفظ التذكرة برقم `{tid}` وإصدار إيصال المتابعة.",
        "saved_rec_moved_msg": "✅ تم حفظ التذكرة `{tid}` ونقلها إلى **الصيانة** — اضغط على تبويبة **«🔧 الصيانة»** بالأعلى للمتابعة.",
        "show_track_card_btn": "🧾 عرض إيصال المتابعة",
        "hide_track_card_btn": "✖️ إخفاء إيصال المتابعة",
        "reg_tickets": "📋 التذاكر المسجلة وتتبع حالة الجهاز",
        "track_search": "بحث سريع برقم التذكرة أو اسم العميل أو الجوال:",
        "track_pick": "اختر تذكرة لعرض إيصال المتابعة ورسالة واتساب وسجل الحركات:",
        "timeline_title": "🕒 سجل تتبع حالة الجهاز (Audit Log)",
        "no_tickets": "لا توجد تذاكر مسجلة بعد.",
        "load_demo": "✨ تعبئة بيانات تجريبية للاختبار",
        "wa_rec_title": "📲 رسالة واتساب جاهزة للعميل (تأكيد الاستلام)",
        "wa_bill_title": "📲 رسالة واتساب جاهزة للعميل (الجاهزية والفاتورة)",
        "wa_open_btn": "💬 إرسال عبر واتساب مباشرة",
        "wa_rec_template": (
            "مرحباً {cust}، تم استلام جهازك ({dev}) في مركز الصيانة.\n"
            "رقم التذكرة: {tid}\n"
            "موعد التسليم المتوقع: {exp}\n"
            "شكراً لثقتك بنا."
        ),
        "wa_bill_template": (
            "مرحباً {cust}، جهازك ({dev}) جاهز للاستلام.\n"
            "رقم التذكرة: {tid}\n"
            "ما تم إنجازه: {rep}\n"
            "الإجمالي شامل الضريبة (15%): {total}\n"
            "حالة الدفع: {pay}"
        ),
        "overdue_badge": "⏰ متأخرة عن موعد التسليم ({exp})",
        "due_today_badge": "📅 موعد التسليم اليوم ({exp})",
        "maint_title": "🔧 قسم الصيانة — التشخيص الفني وتفصيل التكلفة وفحص الجودة",
        "maint_caption": "مراجعة بيانات الاستلام، توثيق الإصلاح، وتحديد تكلفة القطع وأجور اليد.",
        "no_maint_tickets": "📭 لا توجد تذاكر مخصصة لقسم الصيانة حالياً. انتقل إلى تبويبة «🛎️ الاستقبال» لتسجيل تذكرة جديدة.",
        "pick_ticket_maint": "اختر الجهاز / التذكرة الموجودة في الصيانة:",
        "fixed_tid": "**رقم التذكرة الثابت:** `{tid}` | **القسم الحالي:** `{stage}` | **الفني المسؤول:** `{tech}`",
        "cust_info_line": "**العميل:** {cust} | **موظف الاستقبال:** {staff} | **رقم الجوال:** {phone}",
        "dev_info_line": "**معلومات الجهاز:** {dtype} — {brand} (`{sn}`)",
        "specs_info_line": "**مواصفات الجهاز:** {specs}",
        "cust_issue_box": "**📝 مشكلة الجهاز عند الاستقبال:** {issue}",
        "repaired_box": "**✍️ ما عمله الفني مسجلاً:** {rep}",
        "prev_notes": "**ملاحظات فنية سابقة:** {notes}",
        "repair_write_sec": "#### 1️⃣ توثيق ما عمله الفني وفحص الجودة (QA)",
        "repaired_lbl": "اكتب ما عمله الفني بالتفصيل (القطع المستبدلة / الإصلاح):",
        "repaired_ph": "مثال: تم استبدال الشاشة وتنظيف المروحة وتغيير المعجون الحراري واختبار التشغيل...",
        "repaired_empty_msg": "لم يُسجل عمل الفني بعد",
        "qa_lbl": "قائمة فحص الجودة قبل التسليم (QA Checklist):",
        "qa_opts": [
            "فحص الشحن والبطارية",
            "اختبار الشاشة واللمس",
            "اختبار الكاميرا والصوت",
            "اختبار الشبكة والواي فاي",
            "تنظيف الجهاز وإزالة البصمات",
        ],
        "cost_sec": "#### 2️⃣ تفصيل التكلفة (قطع الغيار + أجور الصيانة) والتقرير الفني",
        "decision_lbl": "الإجراء / التشخيص النهائي",
        "decision_opts": [
            "إصلاح عطل / استبدال قطعة",
            "صيانة برمجية ونظام",
            "صيانة وقائية وتنظيف",
            "توصية باستبدال الجهاز",
        ],
        "parts_cost_lbl": "تكلفة قطع الغيار (ر.س)",
        "labor_cost_lbl": "أجور الصيانة / اليد (ر.س)",
        "base_sub_preview": "الإجمالي الأساسي قبل الضريبة: `{sub}`",
        "tech_lbl": "اسم فني الصيانة",
        "tech_notes_lbl": "ملاحظات إضافية لفني الصيانة:",
        "send_bill": "نقل التذكرة بنفس الرقم إلى قسم الحساب بعد الحفظ",
        "save_diag_btn": "🛠️ حفظ عمل الفني ونقل التذكرة",
        "saved_diag_msg": "✅ تم حفظ عمل الفني للتذكرة `{tid}`.",
        "saved_diag_moved_msg": "✅ تم حفظ عمل الفني للتذكرة `{tid}` ونقلها إلى **الحساب** — اضغط على تبويبة **«💳 الحساب»** بالأعلى.",
        "bill_title": "💳 قسم الحساب — الفوترة الضريبية (15% VAT) وتأكيد الدفع",
        "bill_caption": "احتساب تلقائي لقطع الغيار وأجور الصيانة والخصم وضريبة 15% مع إشعار واتساب وطباعة الفاتورة.",
        "no_bill_tickets": "📭 لا توجد فواتير محوّلة إلى قسم الحساب حالياً.",
        "m_in_bill": "فواتير في الحساب",
        "m_paid": "فواتير مدفوعة",
        "m_unpaid": "فواتير غير مدفوعة",
        "m_bill_rev": "إجمالي مبالغ الحساب",
        "filter_pay_lbl": "فلترة فواتير الحساب حسب حالة الدفع:",
        "pay_filter_opts": ["الكل", "غير مدفوع", "مدفوع"],
        "bill_table_title": "#### 📄 فواتير قسم الحساب",
        "no_matching_bills": "لا توجد فواتير في قسم الحساب تطابق حالة الدفع المحددة.",
        "bill_mgmt": "#### 🧾 اعتماد الدفع وحساب الضريبة (15% VAT)",
        "pick_ticket_bill": "اختر الفاتورة المخصصة للحساب:",
        "parts_bill_lbl": "قطع الغيار (ر.س)",
        "labor_bill_lbl": "أجور الصيانة (ر.س)",
        "discount_lbl": "الخصم (ر.س)",
        "vat_chk_lbl": "تطبيق ضريبة القيمة المضافة (15% VAT)",
        "pay_status": "حالة الدفع",
        "pay_opts": ["غير مدفوع", "مدفوع"],
        "pay_method_lbl": "طريقة الدفع",
        "move_stage": "إبقاء الفاتورة في الحساب أو إعادتها للصيانة:",
        "bill_stage_choices": ["الحساب", "الصيانة"],
        "save_bill_btn": "💾 حفظ الفاتورة وحالة الدفع",
        "print_btn": "🖨️ معاينة وطباعة الفاتورة الضريبية",
        "hide_print_btn": "✖️ إخفاء الفاتورة",
        "mgr_title": "🔐 قسم المدير — التحليلات المالية والأرباح والإدارة الكاملة",
        "mgr_warn": "هذا القسم مخصص للمدير ولا يُفتح إلا برقم الدخول الخاص. يمكن لمسؤول التوظيف الاطلاع على الرقم في تبويب «نبذة عن الموقع».",
        "pin_lbl": "أدخل رقم الدخول الخاص بالمدير:",
        "pin_ph": "مثال: MGR-2026",
        "unlock_btn": "🔓 دخول إلى لوحة المدير",
        "pin_ok": "✅ تم التحقق من رقم الدخول وتفعيل جميع الصلاحيات.",
        "pin_err": "❌ رقم الدخول غير صحيح. راجع «نبذة عن الموقع» لمعرفة رقم الدخول المخصص للتجربة.",
        "lock_btn": "🔒 قفل / خروج من قسم المدير",
        "mgr_caption": "لوحة تحكم تنفيذية: مؤشرات الإيرادات والأرباح، التذاكر المتأخرة، أداء الفنيين، والتقرير الموحد.",
        "m_total": "إجمالي التذاكر",
        "m_overdue": "تذاكر متأخرة التسليم",
        "m_total_rev": "إجمالي قيمة الفواتير",
        "m_collected_rev": "الإيرادات المحصّلة",
        "m_parts_total": "إجمالي تكلفة القطع",
        "m_net_profit": "صافي الربح المحصّل",
        "rep_sn": "🔁 **أجهزة ذات زيارات متكررة:** ",
        "rep_times": "مرات",
        "chart_stage": "#### 📈 توزيع التذاكر حسب القسم",
        "chart_tech": "#### 👨‍🔧 إنتاجية الفنيين (عدد التذاكر)",
        "mgr_all_inv_sec": "#### 🧾 التقرير المالي وفاتورة الإدارة الموحدة لكل العملاء",
        "mgr_all_inv_show": "🧾 عرض التقرير الموحد لكل العملاء",
        "mgr_all_inv_hide": "✖️ إخفاء التقرير الموحد",
        "mgr_export_csv": "📥 تصدير قاعدة البيانات (CSV)",
        "mgr_add_sec": "#### ➕ إضافة تذكرة جديدة وتوجيهها لأي قسم مباشرة",
        "mgr_target_stage": "القسم المبدئي للتذكرة",
        "mgr_decision_lbl": "القرار / التشخيص",
        "mgr_cost_lbl": "المبلغ / التكلفة",
        "mgr_create_btn": "➕ إنشاء التذكرة في النظام",
        "mgr_created_msg": "✅ تم إنشاء التذكرة `{tid}` في قسم `{stage}`.",
        "mgr_edit_sec": "#### 🛠️ تعديل وتحكم كامل بأي تذكرة عبر الأقسام",
        "mgr_pick_edit": "اختر العميل / التذكرة المراد إدارتها أو تعديلها:",
        "mgr_stage_lbl": "تحويل التذكرة إلى القسم",
        "mgr_specs_lbl": "مواصفات الجهاز",
        "mgr_rep_lbl": "ما عمله الفني (كتابة)",
        "mgr_notes_lbl": "الملاحظات والتقرير الفني",
        "mgr_save_edit_btn": "💾 حفظ جميع التعديلات على التذكرة",
        "mgr_saved_edit_msg": "✅ تم حفظ جميع تعديلات التذكرة `{tid}` وتحديث قسمها إلى `{stage}`.",
        "mgr_preview_type": "نوع المستند للمعاينة / الطباعة للإدارة:",
        "mgr_preview_opts": ["فاتورة صيانة ودفع ضريبية", "إيصال استلام ومتابعة"],
        "mgr_show_card_btn": "🧾 عرض مستند التذكرة",
        "mgr_hide_card_btn": "✖️ إخفاء مستند التذكرة",
        "search_lbl": "🔎 بحث برقم التذكرة أو اسم العميل أو موظف الاستقبال أو رقم الجوال أو S/N",
        "filt_dept": "فلترة بالقسم",
        "filt_pay": "فلترة بالدفع",
        "all_opt": "الكل",
        "pick_del": "اختر تذكرة للحذف:",
        "del_btn": "🗑️ حذف التذكرة المحددة",
        "del_msg": "تم حذف التذكرة `{tid}`.",
        "add_demo": "✨ إضافة بيانات تجريبية",
        "clear_all": "🗑️ مسح جميع التذاكر",
        "about_title": "📌 نبذة عن النظام والسياسات التشغيلية",
        "about_desc": (
            "منصة متكاملة لإدارة مراكز الصيانة والدعم الفني تربط الاستقبال بالصيانة والحساب والإدارة في مسار رقمي موحد "
            "مع فحص الجودة (QA)، تنبيهات التسليم، والفوترة الضريبية (15% VAT)."
        ),
        "mgr_creds_title": "#### 🔑 بيانات دخول قسم المدير (لمسؤولي التوظيف والمستعرضين)",
        "mgr_pin_line": "**رقم الدخول الخاص بالمدير:** `{pin}`",
        "mgr_pin_hint": "انتقل إلى تبويب «المدير» وأدخل الرقم أعلاه لتجربة التحليلات المالية، حساب صافي الأرباح، تصدير CSV، والتقرير الموحد.",
        "feats_title": "#### ✨ أبرز الإضافات والمزايا التشغيلية:",
        "feats": [
            "- **تفصيل قطع الغيار وأجور اليد:** فصل تكلفة القطع عن أجور الصيانة لحساب صافي الأرباح بدقة في لوحة المدير.",
            "- **مراقبة مواعيد التسليم (SLA):** تنبيهات تلقائية للتذاكر المتأخرة أو المستحقة اليوم.",
            "- **إشعارات واتساب الجاهزة:** إرسال تفاصيل الاستلام أو الفاتورة الضريبية للعميل بضغطة زر.",
            "- **سجل العميل المتكرر وفحص الجودة (QA):** كشف الزيارات السابقة وتوثيق اختبارات الجهاز قبل التسليم.",
        ],
    },
    "en": {
        "dir": "ltr",
        "align": "left",
        "banner_badge": "Unified Operations & Tax Billing • Enterprise Edition",
        "banner_title": "🏢 IT Helpdesk & Maintenance System",
        "banner_sub": "End-to-end ticket lifecycle with QA checklist and 15% VAT tax invoicing",
        "depts": ["Reception", "Maintenance", "Billing", "Manager", "About"],
        "dept_tabs": ["🛎️ Reception", "🔧 Maintenance", "💳 Billing", "🔐 Manager", "📌 About"],
        "stage_lbl": {
            "Reception": "Reception",
            "Maintenance": "Maintenance",
            "Billing": "Billing",
        },
        "stage_opts": ["Reception", "Maintenance", "Billing"],
        "pay_lbl": {
            "Unpaid": "Unpaid",
            "Paid": "Paid",
        },
        "pay_methods": ["Cash", "Mada", "Credit Card / Apple Pay", "Bank Transfer"],
        "active_ticket_bar": "Active Ticket: <span class='pill-id'>{tid}</span> &nbsp;|&nbsp; Customer: <strong>{cust}</strong> &nbsp;|&nbsp; Device: <strong>{dev}</strong> &nbsp;|&nbsp; Stage: <strong>{stage}</strong> &nbsp;|&nbsp; Payment: <strong>{pay}</strong>",
        "rec_title": "🛎️ Reception — Intake, Specs & Tracking Receipt",
        "rec_caption": "Fast intake with device specs, expected delivery tracking, and returning customer detection.",
        "new_tid_msg": "**Ticket & Invoice ID:** `{tid}`",
        "cust_name": "Customer Name",
        "rec_staff": "Receptionist Name",
        "mobile": "Mobile Number",
        "sn": "Serial Number / IMEI",
        "returning_cust_alert": "⭐ **Returning Customer/Device!** Found **{cnt}** previous ticket(s) linked to this phone or serial number.",
        "returning_hist_title": "📜 View Previous Customer Visits",
        "dev_type": "Device Type",
        "brand": "Manufacturer / Brand",
        "rec_specs_sec": "#### 📱 Device Specs",
        "age_lbl": "Device Age (Years)",
        "ram_lbl": "RAM",
        "stor_lbl": "Storage",
        "stor_opts_pc": ["HDD", "SATA SSD", "NVMe M.2 SSD"],
        "cap_lbl_mob": "Storage Capacity",
        "cap_opts_mob": ["64 GB", "128 GB", "256 GB", "512 GB", "1 TB"],
        "os_lbl_mob": "Operating System",
        "os_opts_mob": ["iOS / iPadOS", "Android", "HarmonyOS", "Windows"],
        "rec_date": "Reception Date",
        "exp_delivery_lbl": "Expected Delivery Date",
        "quick_issues_lbl": "Quick Common Fault Tags (auto-appended to description):",
        "quick_issues_opts": [
            "Cracked Screen / Touch Issue",
            "Weak / Faulty Battery",
            "Charging Port Issue",
            "OS Slow / Software Format",
            "Overheating & Internal Cleaning",
            "Device Not Powering On",
        ],
        "init_note": "Reported device issue at reception:",
        "init_note_ph": "Write fault details or physical inspection remarks...",
        "go_maint": "Send ticket with the same ID to Maintenance after saving",
        "assign_tech_lbl": "Assign technician when routing to Maintenance:",
        "custom_tech_lbl": "Enter technician name:",
        "save_rec_btn": "📥 Save Ticket & Issue Tracking Receipt",
        "default_rec_note": "Registered at reception pending technical inspection.",
        "saved_rec_msg": "✅ Ticket `{tid}` saved and tracking receipt generated.",
        "saved_rec_moved_msg": "✅ Ticket `{tid}` saved and routed to **Maintenance** — tap the **«🔧 Maintenance»** tab above.",
        "show_track_card_btn": "🧾 Show Tracking Receipt",
        "hide_track_card_btn": "✖️ Hide Tracking Receipt",
        "reg_tickets": "📋 Registered Tickets & Device Tracking",
        "track_search": "Quick search by Ticket ID, Customer, or Mobile:",
        "track_pick": "Select a ticket to view its receipt, WhatsApp message, and audit log:",
        "timeline_title": "🕒 Device Status Audit Log",
        "no_tickets": "No tickets registered yet.",
        "load_demo": "✨ Load Demo Data",
        "wa_rec_title": "📲 Ready-to-Send Customer WhatsApp (Intake Receipt)",
        "wa_bill_title": "📲 Ready-to-Send Customer WhatsApp (Ready & Tax Invoice)",
        "wa_open_btn": "💬 Open in WhatsApp",
        "wa_rec_template": (
            "Hello {cust}, your device ({dev}) has been checked in at our service center.\n"
            "Ticket ID: {tid}\n"
            "Expected Delivery: {exp}\n"
            "Thank you for choosing us."
        ),
        "wa_bill_template": (
            "Hello {cust}, your device ({dev}) is ready for pickup.\n"
            "Ticket ID: {tid}\n"
            "Work Done: {rep}\n"
            "Total incl. 15% VAT: {total}\n"
            "Payment Status: {pay}"
        ),
        "overdue_badge": "⏰ Overdue Delivery ({exp})",
        "due_today_badge": "📅 Due Today ({exp})",
        "maint_title": "🔧 Maintenance — Technical Diagnosis, Cost Breakdown & QA",
        "maint_caption": "Review intake details, document repair work, and itemize parts vs. labor cost.",
        "no_maint_tickets": "📭 No tickets assigned to Maintenance right now. Switch to «🛎️ Reception» tab to create one.",
        "pick_ticket_maint": "Select Maintenance ticket / device:",
        "fixed_tid": "**Ticket ID:** `{tid}` | **Current Stage:** `{stage}` | **Technician:** `{tech}`",
        "cust_info_line": "**Customer:** {cust} | **Receptionist:** {staff} | **Mobile:** {phone}",
        "dev_info_line": "**Device Info:** {dtype} — {brand} (`{sn}`)",
        "specs_info_line": "**Device Specs:** {specs}",
        "cust_issue_box": "**📝 Reported Device Issue:** {issue}",
        "repaired_box": "**✍️ Technician Work Done:** {rep}",
        "prev_notes": "**Previous Technician Notes:** {notes}",
        "repair_write_sec": "#### 1️⃣ Document Repair Work & QA Checklist",
        "repaired_lbl": "Write what the technician did on the device (replaced parts / fix):",
        "repaired_ph": "Example: Replaced display assembly, cleaned fan & thermal paste, and verified boot...",
        "repaired_empty_msg": "No technician work logged yet",
        "qa_lbl": "Pre-Delivery Quality Assurance (QA Checklist):",
        "qa_opts": [
            "Charging & Battery Test",
            "Display & Touch Test",
            "Camera & Audio Test",
            "Cellular & Wi-Fi Test",
            "Device Cleaning & Sanitization",
        ],
        "cost_sec": "#### 2️⃣ Cost Breakdown (Parts + Labor) & Technician Notes",
        "decision_lbl": "Final Action / Diagnosis",
        "decision_opts": [
            "Part Replacement / Repair",
            "OS & Software Fix",
            "Preventive Maintenance & Cleaning",
            "Device Replacement Recommended",
        ],
        "parts_cost_lbl": "Spare Parts Cost (SAR)",
        "labor_cost_lbl": "Service / Labor Fee (SAR)",
        "base_sub_preview": "Base Subtotal Before VAT: `{sub}`",
        "tech_lbl": "Technician Name",
        "tech_notes_lbl": "Additional Technician Notes:",
        "send_bill": "Send ticket with the same ID to Billing after saving",
        "save_diag_btn": "🛠️ Save Technician Work & Forward",
        "saved_diag_msg": "✅ Technician work saved for ticket `{tid}`.",
        "saved_diag_moved_msg": "✅ Technician work saved for `{tid}` and routed to **Billing** — tap the **«💳 Billing»** tab above.",
        "bill_title": "💳 Billing — Tax Invoicing (15% VAT) & Payment Confirmation",
        "bill_caption": "Itemized parts & labor billing with 15% VAT calculation, WhatsApp pickup notice, and printable tax invoice.",
        "no_bill_tickets": "📭 No invoices transferred to Billing right now.",
        "m_in_bill": "Billing Invoices",
        "m_paid": "Paid Invoices",
        "m_unpaid": "Unpaid Invoices",
        "m_bill_rev": "Billing Total Value",
        "filter_pay_lbl": "Filter Billing Invoices by Payment:",
        "pay_filter_opts": ["All", "Unpaid", "Paid"],
        "bill_table_title": "#### 📄 Billing Invoices",
        "no_matching_bills": "No Billing invoices match the selected payment status.",
        "bill_mgmt": "#### 🧾 Payment Confirmation & VAT (15%) Calculation",
        "pick_ticket_bill": "Select Billing invoice:",
        "parts_bill_lbl": "Spare Parts (SAR)",
        "labor_bill_lbl": "Labor Fee (SAR)",
        "discount_lbl": "Discount (SAR)",
        "vat_chk_lbl": "Apply Value Added Tax (15% VAT)",
        "pay_status": "Payment Status",
        "pay_opts": ["Unpaid", "Paid"],
        "pay_method_lbl": "Payment Method",
        "move_stage": "Keep in Billing or return to Maintenance:",
        "bill_stage_choices": ["Billing", "Maintenance"],
        "save_bill_btn": "💾 Save Invoice & Payment Status",
        "print_btn": "🖨️ Preview & Print Tax Invoice",
        "hide_print_btn": "✖️ Hide Invoice",
        "mgr_title": "🔐 Manager — Financial Analytics, Net Profit & Full Control",
        "mgr_warn": "Restricted to Manager access. Recruiters can view the demo PIN under the «About» tab.",
        "pin_lbl": "Enter Manager Access PIN:",
        "pin_ph": "Example: MGR-2026",
        "unlock_btn": "🔓 Unlock Manager View",
        "pin_ok": "✅ PIN verified and all permissions enabled.",
        "pin_err": "❌ Invalid PIN. Check «About» for the demo access PIN.",
        "lock_btn": "🔒 Lock / Exit Manager View",
        "mgr_caption": "Executive dashboard: Revenue & net profit KPIs, overdue SLA alerts, technician output, and master report.",
        "m_total": "Total Tickets",
        "m_overdue": "Overdue Deliveries",
        "m_total_rev": "Total Billed Value",
        "m_collected_rev": "Collected Revenue",
        "m_parts_total": "Total Parts Cost",
        "m_net_profit": "Collected Net Profit",
        "rep_sn": "🔁 **Repeated Devices:** ",
        "rep_times": "times",
        "chart_stage": "#### 📈 Tickets by Stage",
        "chart_tech": "#### 👨‍🔧 Technician Output (Tickets)",
        "mgr_all_inv_sec": "#### 🧾 Master Financial Report & All-Customers Invoice",
        "mgr_all_inv_show": "🧾 Show Master All-Customers Report",
        "mgr_all_inv_hide": "✖️ Hide Master Report",
        "mgr_export_csv": "📥 Export Database (CSV)",
        "mgr_add_sec": "#### ➕ Create New Ticket & Route to Any Department",
        "mgr_target_stage": "Initial Department",
        "mgr_decision_lbl": "Decision / Diagnosis",
        "mgr_cost_lbl": "Amount / Cost",
        "mgr_create_btn": "➕ Create Ticket in System",
        "mgr_created_msg": "✅ Created ticket `{tid}` in `{stage}`.",
        "mgr_edit_sec": "#### 🛠️ Full Edit & Routing Control for Any Ticket",
        "mgr_pick_edit": "Select customer / ticket to manage or edit:",
        "mgr_stage_lbl": "Route Ticket to Department",
        "mgr_specs_lbl": "Device Specs",
        "mgr_rep_lbl": "Technician Work Done (Written)",
        "mgr_notes_lbl": "Notes & Technical Report",
        "mgr_save_edit_btn": "💾 Save All Ticket Changes",
        "mgr_saved_edit_msg": "✅ Saved all updates for ticket `{tid}` and routed to `{stage}`.",
        "mgr_preview_type": "Document Type for Management Preview / Print:",
        "mgr_preview_opts": ["Service Tax Invoice", "Tracking Receipt"],
        "mgr_show_card_btn": "🧾 Show Ticket Document",
        "mgr_hide_card_btn": "✖️ Hide Ticket Document",
        "search_lbl": "🔎 Search by Ticket ID, Customer, Receptionist, Mobile, or S/N",
        "filt_dept": "Filter by Stage",
        "filt_pay": "Filter by Payment",
        "all_opt": "All",
        "pick_del": "Select ticket to delete:",
        "del_btn": "🗑️ Delete Selected Ticket",
        "del_msg": "Deleted ticket `{tid}`.",
        "add_demo": "✨ Add Demo Data",
        "clear_all": "🗑️ Clear All Tickets",
        "about_title": "📌 About System & Operational Policies",
        "about_desc": (
            "An end-to-end helpdesk & maintenance operations platform connecting Reception, Maintenance, Billing, and Management "
            "with QA checklists, SLA delivery alerts, and 15% VAT tax invoicing."
        ),
        "mgr_creds_title": "#### 🔑 Manager Access Credentials (For Recruiters & Reviewers)",
        "mgr_pin_line": "**Manager Access PIN:** `{pin}`",
        "mgr_pin_hint": "Switch to the «Manager» tab and enter the PIN above to explore financial KPIs, net profit tracking, CSV export, and the master report.",
        "feats_title": "#### ✨ Newly Added Operational Features:",
        "feats": [
            "- **Itemized Parts & Labor Billing:** Separates spare parts cost from labor fees to calculate net profit automatically in the Manager dashboard.",
            "- **Delivery SLA Tracking:** Flags overdue and due-today devices across Reception, Maintenance, and Management.",
            "- **One-Click WhatsApp Updates:** Generates ready-to-send intake and pickup/invoice messages for customers.",
            "- **Returning Customer History & QA:** Detects repeat visits at intake and enforces quality checks before billing.",
        ],
    },
}

if "lang" not in st.session_state:
    st.session_state.lang = "ar"

if "draft_ticket_id" not in st.session_state:
    st.session_state.draft_ticket_id = generate_unique_ticket_id()

if "current_ticket_id" not in st.session_state:
    st.session_state.current_ticket_id = None

if "mgr_last_picked_tid" not in st.session_state:
    st.session_state.mgr_last_picked_tid = None

if "manager_unlocked" not in st.session_state:
    st.session_state.manager_unlocked = False

if "show_invoice_panel" not in st.session_state:
    st.session_state.show_invoice_panel = False

if "show_tracking_card" not in st.session_state:
    st.session_state.show_tracking_card = False

if "show_mgr_card" not in st.session_state:
    st.session_state.show_mgr_card = False

if "show_mgr_all_invoice" not in st.session_state:
    st.session_state.show_mgr_all_invoice = False

if "flash_notice" not in st.session_state:
    st.session_state.flash_notice = ""

_, lang_col1, lang_col2 = st.columns([4, 1.3, 1.3])
with lang_col1:
    if st.button("🇸🇦 العربية", type="primary" if st.session_state.lang == "ar" else "secondary", key="btn_lang_ar"):
        st.session_state.lang = "ar"
        st.rerun()
with lang_col2:
    if st.button("🇬🇧 English", type="primary" if st.session_state.lang == "en" else "secondary", key="btn_lang_en"):
        st.session_state.lang = "en"
        st.rerun()

t = TEXTS[st.session_state.lang]
border_prop = "border-right: 5px solid #818cf8;" if t["dir"] == "rtl" else "border-left: 5px solid #818cf8;"

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    :root, html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        color-scheme: light !important;
    }}

    html, body, [class*="css"], .stApp {{
        font-family: 'Cairo', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        color: #0f172a !important;
    }}

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        direction: {t["dir"]};
        text-align: {t["align"]};
        background: radial-gradient(circle at top right, #eef2ff 0%, #f8fafc 45%, #f1f5f9 100%) !important;
        color: #0f172a !important;
    }}

    header[data-testid="stHeader"] {{
        background: rgba(248, 250, 252, 0.9) !important;
        backdrop-filter: blur(8px);
    }}

    .stMarkdown, .stMarkdown p, .stMarkdown li, label, span, div[data-testid="stText"] {{
        color: #0f172a;
    }}

    .block-container {{
        max-width: 860px;
        padding-top: 1.1rem;
        padding-bottom: 3.5rem;
    }}

    .app-banner {{
        background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #3730a3 100%) !important;
        color: #ffffff !important;
        padding: 22px 24px;
        border-radius: 18px;
        margin-bottom: 14px;
        box-shadow: 0 12px 28px -6px rgba(30, 27, 75, 0.25);
        {border_prop}
    }}
    .banner-pill {{
        display: inline-block;
        background: rgba(255, 255, 255, 0.14) !important;
        border: 1px solid rgba(255, 255, 255, 0.24) !important;
        color: #e0e7ff !important;
        font-size: 11.5px;
        font-weight: 700;
        padding: 3px 12px;
        border-radius: 999px;
        margin-bottom: 8px;
    }}
    .app-banner h2 {{
        margin: 0 0 6px 0;
        color: #ffffff !important;
        font-size: 22px;
        font-weight: 800;
    }}
    .app-banner p {{
        margin: 0;
        color: #c7d2fe !important;
        font-size: 13.5px;
    }}

    div[data-testid="stTabs"] [data-baseweb="tab-list"] {{
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 14px !important;
        padding: 6px !important;
        gap: 6px !important;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05) !important;
        overflow-x: auto !important;
    }}
    div[data-testid="stTabs"] button[data-baseweb="tab"] {{
        border-radius: 10px !important;
        padding: 10px 16px !important;
        font-weight: 700 !important;
        font-size: 14px !important;
        color: #334155 !important;
        background: #f8fafc !important;
        border: 1px solid transparent !important;
        transition: all 0.18s ease !important;
        white-space: nowrap !important;
    }}
    div[data-testid="stTabs"] button[data-baseweb="tab"]:hover {{
        background: #eef2ff !important;
        color: #4f46e5 !important;
    }}
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {{
        background: linear-gradient(135deg, #4f46e5 0%, #3730a3 100%) !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.28) !important;
    }}
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] p,
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] span {{
        color: #ffffff !important;
    }}
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"],
    div[data-testid="stTabs"] [data-baseweb="tab-border"] {{
        display: none !important;
    }}

    .active-strip {{
        background: linear-gradient(90deg, #eef2ff 0%, #f5f3ff 100%) !important;
        border: 1px solid #c7d2fe !important;
        border-inline-start: 4px solid #4f46e5 !important;
        border-radius: 12px;
        padding: 11px 16px;
        margin-top: 6px;
        margin-bottom: 14px;
        font-size: 13.5px;
        color: #1e1b4b !important;
        box-shadow: 0 2px 6px rgba(79, 70, 229, 0.06);
    }}
    .pill-id {{
        background: #4f46e5 !important;
        color: #ffffff !important;
        padding: 2px 10px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 12.5px;
    }}

    div[data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 16px !important;
        padding: 6px !important;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.04);
    }}

    .stButton > button[kind="primary"] {{
        background: linear-gradient(135deg, #4f46e5 0%, #3730a3 100%) !important;
        color: #ffffff !important;
        border: none !important;
        font-weight: 700 !important;
        box-shadow: 0 4px 14px rgba(79, 70, 229, 0.28);
    }}
    .stButton > button[kind="primary"] p {{
        color: #ffffff !important;
    }}
    .stButton > button[kind="primary"]:hover {{
        background: linear-gradient(135deg, #4338ca 0%, #312e81 100%) !important;
        color: #ffffff !important;
    }}
    .stButton > button {{
        width: 100%;
        min-height: 44px;
        font-size: 13.5px;
        font-weight: 700;
        border-radius: 12px;
        background-color: #ffffff !important;
        color: #1e1b4b !important;
        border: 1.5px solid #cbd5e1 !important;
        transition: all 0.18s ease;
    }}
    .stButton > button:hover {{
        border-color: #4f46e5 !important;
        background-color: #eef2ff !important;
        color: #3730a3 !important;
    }}

    div[data-testid="stMetric"] {{
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-top: 3.5px solid #4f46e5 !important;
        border-radius: 14px;
        padding: 14px 16px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }}
    div[data-testid="stMetricValue"] {{
        font-size: 19px;
        font-weight: 800;
        color: #1e1b4b !important;
    }}
    div[data-testid="stMetricLabel"] {{
        color: #64748b !important;
        font-size: 12px;
        font-weight: 600;
    }}

    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    textarea,
    input {{
        border-radius: 10px !important;
        border-color: #cbd5e1 !important;
        background-color: #f8fafc !important;
        color: #0f172a !important;
    }}
    ul[role="listbox"], li[role="option"] {{
        background-color: #ffffff !important;
        color: #0f172a !important;
    }}
    div[data-testid="stDataFrame"] {{
        border: 1px solid #e2e8f0 !important;
        border-radius: 12px;
        overflow: hidden;
        background-color: #ffffff !important;
    }}

    .audit-item {{
        background: #f8fafc !important;
        border: 1px solid #e2e8f0 !important;
        border-inline-start: 3.5px solid #6366f1 !important;
        border-radius: 8px;
        padding: 7px 12px;
        margin-bottom: 6px;
        font-size: 12.5px;
        color: #334155 !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="app-banner">
        <div class="banner-pill">{t["banner_badge"]}</div>
        <h2>{t["banner_title"]}</h2>
        <p>{t["banner_sub"]}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

df_all = pd.read_sql_query("SELECT * FROM tickets", conn)
if not df_all.empty:
    df_all["stage_code"] = df_all["stage"].map(normalize_stage)
    df_all["pay_code"] = df_all["payment_status"].map(normalize_payment)
    df_all["stage_disp"] = df_all["stage_code"].map(t["stage_lbl"])
    df_all["pay_disp"] = df_all["pay_code"].map(t["pay_lbl"])
    df_all["del_state"] = df_all.apply(
        lambda r: get_delivery_state(r.get("expected_delivery"), r.get("pay_code")), axis=1
    )

if st.session_state.current_ticket_id and not df_all.empty:
    match_cur = df_all[df_all["ticket_id"] == st.session_state.current_ticket_id]
    if not match_cur.empty:
        cur_row = match_cur.iloc[0]
        st.markdown(
            f"""
            <div class="active-strip">
                {t["active_ticket_bar"].format(
                    tid=html.escape(str(cur_row.get("ticket_id", "-"))),
                    cust=html.escape(str(cur_row.get("customer_name", "-"))),
                    dev=html.escape(f"{cur_row.get('device_type', '-')} - {cur_row.get('brand', '-')}"),
                    stage=html.escape(str(cur_row.get("stage_disp", "-"))),
                    pay=html.escape(str(cur_row.get("pay_disp", "-"))),
                )}
            </div>
            """,
            unsafe_allow_html=True,
        )

if st.session_state.flash_notice:
    st.success(st.session_state.flash_notice)
    st.session_state.flash_notice = ""

tab_rec, tab_maint, tab_bill, tab_mgr, tab_about = st.tabs(t["dept_tabs"])

# ==========================================
# 0. الاستقبال / Reception
# ==========================================
with tab_rec:
    st.subheader(t["rec_title"])
    st.caption(t["rec_caption"])

    active_new_id = st.session_state.draft_ticket_id
    st.success(t["new_tid_msg"].format(tid=active_new_id))

    with st.container(border=True):
        c_nm, c_st = st.columns(2)
        with c_nm:
            customer_name = st.text_input(t["cust_name"], "ريما القحطاني", key="rec_cust_name")
        with c_st:
            reception_staff = st.text_input(t["rec_staff"], "سالم الدوسري", key="rec_staff_name")

        c_ph, c_sn = st.columns(2)
        with c_ph:
            customer_phone = st.text_input(t["mobile"], "0501234567", key="rec_phone").strip()
        with c_sn:
            device_sn = st.text_input(t["sn"], "SN-77412908", key="rec_sn").strip()

        if not df_all.empty and (customer_phone or device_sn):
            prev_visits = df_all[
                ((df_all["customer_phone"] == customer_phone) & (customer_phone != ""))
                | ((df_all["device_sn"] == device_sn) & (device_sn != ""))
            ]
            if not prev_visits.empty:
                st.info(t["returning_cust_alert"].format(cnt=len(prev_visits)))
                with st.expander(t["returning_hist_title"]):
                    for _, pv in prev_visits.iterrows():
                        st.markdown(
                            f"- **{pv['ticket_id']}** ({pv['ticket_date']}): {pv['device_type']} - {pv['brand']} | "
                            f"_{pv['customer_issue']}_ → **{pv['repaired_text']}** (`{pv['cost_est']}`)"
                        )

        lang_brands_map = DEVICE_BRANDS[st.session_state.lang]
        device_type_options = list(lang_brands_map.keys())

        c_ty, c_br = st.columns(2)
        with c_ty:
            device_type = st.selectbox(t["dev_type"], device_type_options, key="rec_dev_type")
        with c_br:
            matching_brands = lang_brands_map[device_type]
            brand = st.selectbox(t["brand"], matching_brands, key="rec_brand")

        st.markdown(t["rec_specs_sec"])
        mobile_mode = is_mobile_or_tablet(device_type)
        device_age = st.slider(t["age_lbl"], 0, 15, 2, key="rec_age")
        c_r, c_s = st.columns(2)
        if mobile_mode:
            with c_r:
                spec_a = st.selectbox(t["cap_lbl_mob"], t["cap_opts_mob"], index=2, key="rec_cap")
            with c_s:
                spec_b = st.selectbox(t["os_lbl_mob"], t["os_opts_mob"], key="rec_os")
        else:
            with c_r:
                spec_a = st.selectbox(t["ram_lbl"], ["4 GB", "8 GB", "16 GB", "32 GB", "64 GB"], index=1, key="rec_ram")
            with c_s:
                spec_b = st.selectbox(t["stor_lbl"], t["stor_opts_pc"], key="rec_stor")

        c_dt, c_exp = st.columns(2)
        with c_dt:
            ticket_date = st.date_input(t["rec_date"], datetime.now(), key="rec_date")
        with c_exp:
            expected_delivery = st.date_input(t["exp_delivery_lbl"], datetime.now() + timedelta(days=2), key="rec_exp_del")

        quick_faults = st.multiselect(t["quick_issues_lbl"], t["quick_issues_opts"], key="rec_q_faults")
        initial_note = st.text_area(t["init_note"], placeholder=t["init_note_ph"], key="rec_init_note")
        go_to_maint = st.checkbox(t["go_maint"], value=True, key="rec_go_maint")

        assigned_tech = "فهد المطيري"
        if go_to_maint:
            tech_choice = st.selectbox(t["assign_tech_lbl"], TECH_OPTIONS, key="rec_tech_sel")
            if tech_choice == "فني آخر (اكتب الاسم)":
                assigned_tech = st.text_input(t["custom_tech_lbl"], value="فهد المطيري", key="rec_tech_custom").strip() or "فهد المطيري"
            else:
                assigned_tech = tech_choice

        if st.button(t["save_rec_btn"], type="primary", key="rec_save_btn"):
            next_stage = "Maintenance" if go_to_maint else "Reception"
            tags_prefix = f"[{' + '.join(quick_faults)}] " if quick_faults else ""
            raw_issue = initial_note.strip() if initial_note.strip() else ("" if quick_faults else t["default_rec_note"])
            issue_val = f"{tags_prefix}{raw_issue}".strip()

            age_unit = "سنوات" if st.session_state.lang == "ar" and device_age != 1 else ("سنة" if st.session_state.lang == "ar" else "yrs")
            specs_val = f"{spec_a} | {spec_b} | {device_age} {age_unit}"

            init_hist = append_history(
                "[]",
                t["depts"][0],
                f"تم فتح التذكرة وإصدار إيصال متابعة -> {t['stage_lbl'][next_stage]} (الفني: {assigned_tech})"
            )

            cursor.execute("""
                INSERT OR REPLACE INTO tickets (
                    ticket_id, customer_name, reception_staff, customer_phone, device_sn,
                    device_type, brand, device_specs, customer_issue, repaired_text,
                    tech_notes, priority, decision, stage, payment_status, payment_method,
                    ticket_date, technician_name, cost_est, status_history,
                    expected_delivery, discount_val, vat_included, qa_checks,
                    parts_cost, labor_cost
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                active_new_id,
                customer_name.strip(),
                reception_staff.strip(),
                customer_phone,
                device_sn,
                device_type,
                brand,
                specs_val,
                issue_val,
                t["repaired_empty_msg"],
                "",
                "",
                "Pending",
                next_stage,
                "Unpaid",
                "لم يُحدد بعد",
                str(ticket_date),
                assigned_tech,
                "0 SAR",
                init_hist,
                str(expected_delivery),
                "0",
                "1",
                "[]",
                "0",
                "0",
            ))
            conn.commit()

            st.session_state.current_ticket_id = active_new_id
            st.session_state.draft_ticket_id = generate_unique_ticket_id()
            st.session_state.flash_notice = (
                t["saved_rec_moved_msg"].format(tid=active_new_id)
                if go_to_maint
                else t["saved_rec_msg"].format(tid=active_new_id)
            )
            st.rerun()

    st.markdown("---")
    st.markdown(f"#### {t['reg_tickets']}")
    if df_all.empty:
        st.info(t["no_tickets"])
        if st.button(t["load_demo"], key="rec_load_demo"):
            load_demo_data()
            st.rerun()
    else:
        q_track = st.text_input(t["track_search"], key="track_q")
        track_df = df_all.copy()
        if q_track.strip():
            m = (
                track_df["ticket_id"].str.contains(q_track.strip(), case=False, na=False)
                | track_df["customer_name"].str.contains(q_track.strip(), case=False, na=False)
                | track_df["customer_phone"].str.contains(q_track.strip(), case=False, na=False)
            )
            track_df = track_df[m]

        if not track_df.empty:
            if st.session_state.lang == "ar":
                disp_df = track_df.rename(columns={
                    "ticket_id": "رقم التذكرة",
                    "customer_name": "اسم العميل",
                    "device_type": "نوع الجهاز",
                    "device_specs": "مواصفات الجهاز",
                    "expected_delivery": "التسليم المتوقع",
                    "stage_disp": "القسم الحالي",
                })
                st.dataframe(
                    disp_df[["رقم التذكرة", "اسم العميل", "نوع الجهاز", "مواصفات الجهاز", "التسليم المتوقع", "القسم الحالي"]],
                    use_container_width=True,
                )
            else:
                disp_df = track_df.rename(columns={
                    "ticket_id": "Ticket ID",
                    "customer_name": "Customer",
                    "device_type": "Device",
                    "device_specs": "Device Specs",
                    "expected_delivery": "Est. Delivery",
                    "stage_disp": "Stage",
                })
                st.dataframe(
                    disp_df[["Ticket ID", "Customer", "Device", "Device Specs", "Est. Delivery", "Stage"]],
                    use_container_width=True,
                )

            rec_ids = track_df["ticket_id"].tolist()
            rec_def = 0
            if st.session_state.current_ticket_id in rec_ids:
                rec_def = rec_ids.index(st.session_state.current_ticket_id)
            picked_rec_id = st.selectbox(t["track_pick"], rec_ids, index=rec_def, key="rec_pick_track")
            r_row = track_df[track_df["ticket_id"] == picked_rec_id].iloc[0].to_dict()

            del_st = get_delivery_state(r_row.get("expected_delivery"), r_row.get("pay_code"))
            if del_st == "overdue":
                st.error(t["overdue_badge"].format(exp=r_row.get("expected_delivery", "-")))
            elif del_st == "today":
                st.warning(t["due_today_badge"].format(exp=r_row.get("expected_delivery", "-")))

            tc1, tc2 = st.columns(2)
            with tc1:
                if st.button(t["show_track_card_btn"], type="primary", key="rec_show_card"):
                    st.session_state.show_tracking_card = True
                    st.rerun()
            with tc2:
                if st.session_state.show_tracking_card and st.button(t["hide_track_card_btn"], key="rec_hide_card"):
                    st.session_state.show_tracking_card = False
                    st.rerun()

            if st.session_state.show_tracking_card:
                render_unified_document_card(
                    r_row,
                    r_row["stage_disp"],
                    is_rtl=(st.session_state.lang == "ar"),
                    mode="tracking",
                )

            with st.expander(t["wa_rec_title"], expanded=False):
                wa_rec_msg = t["wa_rec_template"].format(
                    cust=r_row.get("customer_name", "-"),
                    dev=f"{r_row.get('device_type', '-')} - {r_row.get('brand', '-')}",
                    tid=r_row.get("ticket_id", "-"),
                    exp=r_row.get("expected_delivery") or "-",
                )
                st.code(wa_rec_msg, language=None)
                render_whatsapp_button(t["wa_open_btn"], build_whatsapp_url(r_row.get("customer_phone"), wa_rec_msg))

            with st.container(border=True):
                st.markdown(f"**{t['timeline_title']}**")
                for h_item in parse_history(r_row.get("status_history", "[]")):
                    st.markdown(f'<div class="audit-item">{html.escape(h_item)}</div>', unsafe_allow_html=True)

# ==========================================
# 1. الصيانة / Maintenance
# ==========================================
with tab_maint:
    st.subheader(t["maint_title"])
    st.caption(t["maint_caption"])

    maint_df = df_all[df_all["stage_code"] == "Maintenance"].copy() if not df_all.empty else pd.DataFrame()

    if maint_df.empty:
        st.info(t["no_maint_tickets"])
        if df_all.empty and st.button(t["load_demo"], key="maint_load_demo"):
            load_demo_data()
            st.rerun()
    else:
        ticket_ids = maint_df["ticket_id"].tolist()
        default_idx = 0
        if st.session_state.current_ticket_id in ticket_ids:
            default_idx = ticket_ids.index(st.session_state.current_ticket_id)

        def fmt_maint(tid):
            r = maint_df[maint_df["ticket_id"] == tid].iloc[0]
            flag = "⏰ " if r.get("del_state") == "overdue" else ""
            return f"{flag}{r['ticket_id']} | {r['customer_name']} — {r['device_type']} ({r['brand']})"

        chosen_id = st.selectbox(t["pick_ticket_maint"], ticket_ids, index=default_idx, format_func=fmt_maint, key="maint_sel_tid")
        st.session_state.current_ticket_id = chosen_id
        row = maint_df[maint_df["ticket_id"] == chosen_id].iloc[0]

        if row.get("del_state") == "overdue":
            st.error(t["overdue_badge"].format(exp=row.get("expected_delivery", "-")))
        elif row.get("del_state") == "today":
            st.warning(t["due_today_badge"].format(exp=row.get("expected_delivery", "-")))

        with st.container(border=True):
            st.write(
                t["fixed_tid"].format(
                    tid=row.get("ticket_id", "-"),
                    stage=row.get("stage_disp", "-"),
                    tech=row.get("technician_name", "فهد المطيري"),
                )
            )
            st.write(
                t["cust_info_line"].format(
                    cust=row.get("customer_name", "-"),
                    staff=row.get("reception_staff", "-"),
                    phone=row.get("customer_phone", "-"),
                )
            )
            st.write(
                t["dev_info_line"].format(
                    dtype=row.get("device_type", "-"),
                    brand=row.get("brand", "-"),
                    sn=row.get("device_sn", "-"),
                )
            )
            st.write(t["specs_info_line"].format(specs=row.get("device_specs", "-")))
            st.warning(t["cust_issue_box"].format(issue=row.get("customer_issue", "-")))
            st.success(t["repaired_box"].format(rep=row.get("repaired_text", "-")))
            if row.get("tech_notes"):
                st.info(t["prev_notes"].format(notes=row.get("tech_notes", "")))

        with st.container(border=True):
            st.markdown(t["repair_write_sec"])
            cur_rep = str(row.get("repaired_text", ""))
            default_rep_val = "" if cur_rep in ["لم يُسجل عمل الفني بعد", "No technician work logged yet"] else cur_rep
            repaired_input = st.text_area(t["repaired_lbl"], value=default_rep_val, placeholder=t["repaired_ph"], key=f"m_rep_{chosen_id}")

            existing_qa = parse_history(row.get("qa_checks", "[]"))
            valid_qa_defaults = [q for q in existing_qa if q in t["qa_opts"]]
            qa_selected = st.multiselect(t["qa_lbl"], t["qa_opts"], default=valid_qa_defaults, key=f"m_qa_{chosen_id}")

            st.markdown(t["cost_sec"])
            dec_idx = 0
            if row.get("decision") in t["decision_opts"]:
                dec_idx = t["decision_opts"].index(row.get("decision"))
            decision_val = st.selectbox(t["decision_lbl"], t["decision_opts"], index=dec_idx, key=f"m_dec_{chosen_id}")

            existing_parts = parse_sar_amount(row.get("parts_cost"))
            existing_labor = parse_sar_amount(row.get("labor_cost"))
            if existing_parts == 0 and existing_labor == 0:
                fallback_base = parse_sar_amount(row.get("cost_est"))
                existing_labor = fallback_base if fallback_base > 0 else 100.0

            c_p, c_l = st.columns(2)
            with c_p:
                parts_in = st.text_input(
                    t["parts_cost_lbl"],
                    value=str(int(existing_parts) if existing_parts % 1 == 0 else existing_parts),
                    key=f"m_parts_{chosen_id}",
                )
            with c_l:
                labor_in = st.text_input(
                    t["labor_cost_lbl"],
                    value=str(int(existing_labor) if existing_labor % 1 == 0 else existing_labor),
                    key=f"m_labor_{chosen_id}",
                )

            p_num, l_num, sub_num, _, _, _ = compute_billing_totals(parts_in, labor_in, "0", False)
            st.caption(t["base_sub_preview"].format(sub=format_sar(sub_num)))

            tech_person = st.text_input(t["tech_lbl"], value=str(row.get("technician_name") or "فهد المطيري"), key=f"m_tech_{chosen_id}")
            tech_notes = st.text_area(t["tech_notes_lbl"], value=str(row.get("tech_notes") or ""), key=f"m_notes_{chosen_id}")
            send_to_billing = st.checkbox(t["send_bill"], value=True, key=f"m_bill_{chosen_id}")

            if st.button(t["save_diag_btn"], type="primary", key=f"m_save_{chosen_id}"):
                rep_final = repaired_input.strip() if repaired_input.strip() else t["repaired_empty_msg"]
                if qa_selected:
                    qa_summary = f" [QA: {len(qa_selected)}/{len(t['qa_opts'])}]"
                    if "[QA:" not in rep_final:
                        rep_final = f"{rep_final}{qa_summary}"
                new_stage = "Billing" if send_to_billing else "Maintenance"
                base_cost_str = format_sar(sub_num)
                upd_hist = append_history(
                    row.get("status_history", "[]"),
                    t["depts"][1],
                    f"الفني ({tech_person.strip()}): {rep_final[:45]} | التكلفة: {base_cost_str} -> {t['stage_lbl'][new_stage]}"
                )

                cursor.execute("""
                    UPDATE tickets
                    SET repaired_text = ?, tech_notes = ?, decision = ?,
                        stage = ?, technician_name = ?, cost_est = ?,
                        parts_cost = ?, labor_cost = ?, qa_checks = ?, status_history = ?
                    WHERE ticket_id = ?
                """, (
                    rep_final,
                    tech_notes.strip(),
                    decision_val,
                    new_stage,
                    tech_person.strip(),
                    base_cost_str,
                    str(p_num),
                    str(l_num),
                    json.dumps(qa_selected, ensure_ascii=False),
                    upd_hist,
                    chosen_id,
                ))
                conn.commit()
                st.session_state.current_ticket_id = chosen_id
                st.session_state.flash_notice = (
                    t["saved_diag_moved_msg"].format(tid=chosen_id)
                    if send_to_billing
                    else t["saved_diag_msg"].format(tid=chosen_id)
                )
                st.rerun()

# ==========================================
# 2. الحساب / Billing
# ==========================================
with tab_bill:
    st.subheader(t["bill_title"])
    st.caption(t["bill_caption"])

    billing_pool = df_all[df_all["stage_code"] == "Billing"].copy() if not df_all.empty else pd.DataFrame()

    if billing_pool.empty:
        st.info(t["no_bill_tickets"])
        if df_all.empty and st.button(t["load_demo"], type="primary", key="bill_load_demo"):
            load_demo_data()
            st.rerun()
    else:
        bill_total_val = sum(parse_sar_amount(x) for x in billing_pool["cost_est"])
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(t["m_in_bill"], len(billing_pool))
        m2.metric(t["m_paid"], len(billing_pool[billing_pool["pay_code"] == "Paid"]))
        m3.metric(t["m_unpaid"], len(billing_pool[billing_pool["pay_code"] == "Unpaid"]))
        m4.metric(t["m_bill_rev"], format_sar(bill_total_val))

        pay_filter_sel = st.selectbox(t["filter_pay_lbl"], t["pay_filter_opts"], key="bill_pay_filter")

        filtered_bill = billing_pool.copy()
        if pay_filter_sel == t["pay_filter_opts"][1]:
            filtered_bill = filtered_bill[filtered_bill["pay_code"] == "Unpaid"]
        elif pay_filter_sel == t["pay_filter_opts"][2]:
            filtered_bill = filtered_bill[filtered_bill["pay_code"] == "Paid"]

        st.markdown(t["bill_table_title"])
        if filtered_bill.empty:
            st.info(t["no_matching_bills"])
        else:
            if st.session_state.lang == "ar":
                disp_bill = filtered_bill.rename(columns={
                    "ticket_id": "رقم التذكرة",
                    "customer_name": "اسم العميل",
                    "repaired_text": "ما عمله الفني",
                    "cost_est": "الإجمالي",
                    "pay_disp": "حالة الدفع",
                    "payment_method": "طريقة الدفع",
                })
                st.dataframe(
                    disp_bill[["رقم التذكرة", "اسم العميل", "ما عمله الفني", "الإجمالي", "حالة الدفع", "طريقة الدفع"]],
                    use_container_width=True,
                )
            else:
                disp_bill = filtered_bill.rename(columns={
                    "ticket_id": "Ticket ID",
                    "customer_name": "Customer",
                    "repaired_text": "Technician Work",
                    "cost_est": "Total",
                    "pay_disp": "Payment",
                    "payment_method": "Method",
                })
                st.dataframe(
                    disp_bill[["Ticket ID", "Customer", "Technician Work", "Total", "Payment", "Method"]],
                    use_container_width=True,
                )

        bill_ids = billing_pool["ticket_id"].tolist()
        bill_default = 0
        if st.session_state.current_ticket_id in bill_ids:
            bill_default = bill_ids.index(st.session_state.current_ticket_id)

        st.markdown(t["bill_mgmt"])

        def fmt_bill(tid):
            r = billing_pool[billing_pool["ticket_id"] == tid].iloc[0]
            return f"{r['ticket_id']} | {r['customer_name']} ({r['pay_disp']})"

        with st.container(border=True):
            bill_id = st.selectbox(t["pick_ticket_bill"], bill_ids, index=bill_default, format_func=fmt_bill, key="bill_sel_tid")
            st.session_state.current_ticket_id = bill_id
            brow = billing_pool[billing_pool["ticket_id"] == bill_id].iloc[0]

            raw_parts = parse_sar_amount(brow.get("parts_cost"))
            raw_labor = parse_sar_amount(brow.get("labor_cost"))
            if raw_parts == 0 and raw_labor == 0:
                raw_labor = parse_sar_amount(brow.get("cost_est"))

            c_pt, c_lb, c_disc = st.columns(3)
            with c_pt:
                b_parts_in = st.text_input(
                    t["parts_bill_lbl"],
                    value=str(int(raw_parts) if raw_parts % 1 == 0 else raw_parts),
                    key=f"b_parts_{bill_id}",
                )
            with c_lb:
                b_labor_in = st.text_input(
                    t["labor_bill_lbl"],
                    value=str(int(raw_labor) if raw_labor % 1 == 0 else raw_labor),
                    key=f"b_labor_{bill_id}",
                )
            with c_disc:
                disc_in = st.text_input(t["discount_lbl"], value=str(brow.get("discount_val") or "0"), key=f"b_disc_{bill_id}")

            c_pay, c_meth = st.columns(2)
            with c_pay:
                pay_default_idx = 1 if brow.get("pay_code") == "Paid" else 0
                new_pay_lbl = st.selectbox(t["pay_status"], t["pay_opts"], index=pay_default_idx, key=f"b_pay_{bill_id}")
                new_pay_db = "Paid" if new_pay_lbl == t["pay_opts"][1] else "Unpaid"
            with c_meth:
                meth_idx = 0
                if brow.get("payment_method") in t["pay_methods"]:
                    meth_idx = t["pay_methods"].index(brow.get("payment_method"))
                new_method = st.selectbox(t["pay_method_lbl"], t["pay_methods"], index=meth_idx, key=f"b_meth_{bill_id}")

            apply_vat = st.checkbox(t["vat_chk_lbl"], value=(str(brow.get("vat_included", "1")) == "1"), key=f"b_vat_{bill_id}")
            parts_v, labor_v, sub_v, disc_v, vat_v, grand_v = compute_billing_totals(b_parts_in, b_labor_in, disc_in, apply_vat)
            final_total_str = format_sar(grand_v)

            st.info(
                f"**قطع الغيار:** `{format_sar(parts_v)}` &nbsp;|&nbsp; "
                f"**أجور الصيانة:** `{format_sar(labor_v)}` &nbsp;|&nbsp; "
                f"**الخصم:** `{format_sar(disc_v)}` &nbsp;|&nbsp; "
                f"**ضريبة 15%:** `{format_sar(vat_v)}` &nbsp;|&nbsp; "
                f"**الإجمالي النهائي:** `{final_total_str}`"
            )

            move_stage_lbl = st.selectbox(t["move_stage"], t["bill_stage_choices"], index=0, key=f"b_stg_{bill_id}")
            stage_to_db = "Billing" if move_stage_lbl == t["bill_stage_choices"][0] else "Maintenance"

            if st.button(t["save_bill_btn"], type="primary", key=f"b_save_{bill_id}"):
                pay_hist = append_history(
                    brow.get("status_history", "[]"),
                    t["depts"][2],
                    f"حالة الدفع: {new_pay_lbl} ({new_method}) — الإجمالي شامل الضريبة: {final_total_str}"
                )
                cursor.execute("""
                    UPDATE tickets
                    SET cost_est = ?, parts_cost = ?, labor_cost = ?, discount_val = ?, vat_included = ?,
                        payment_status = ?, payment_method = ?, stage = ?, status_history = ?
                    WHERE ticket_id = ?
                """, (
                    final_total_str,
                    str(parts_v),
                    str(labor_v),
                    str(disc_v),
                    "1" if apply_vat else "0",
                    new_pay_db,
                    new_method,
                    stage_to_db,
                    pay_hist,
                    bill_id,
                ))
                conn.commit()
                st.session_state.current_ticket_id = bill_id
                st.session_state.flash_notice = f"✅ تم حفظ الفاتورة `{bill_id}` ({new_pay_lbl})."
                st.rerun()

            b_act1, b_act2 = st.columns(2)
            with b_act1:
                if st.button(t["print_btn"], key="bill_show_card"):
                    st.session_state.show_invoice_panel = True
                    st.rerun()
            with b_act2:
                if st.session_state.show_invoice_panel and st.button(t["hide_print_btn"], key="bill_hide_card"):
                    st.session_state.show_invoice_panel = False
                    st.rerun()

        with st.expander(t["wa_bill_title"], expanded=False):
            wa_bill_msg = t["wa_bill_template"].format(
                cust=brow.get("customer_name", "-"),
                dev=f"{brow.get('device_type', '-')} - {brow.get('brand', '-')}",
                tid=brow.get("ticket_id", "-"),
                rep=brow.get("repaired_text", "-"),
                total=final_total_str,
                pay=new_pay_lbl,
            )
            st.code(wa_bill_msg, language=None)
            render_whatsapp_button(t["wa_open_btn"], build_whatsapp_url(brow.get("customer_phone"), wa_bill_msg))

        if st.session_state.show_invoice_panel:
            render_unified_document_card(
                brow.to_dict(),
                move_stage_lbl,
                is_rtl=(st.session_state.lang == "ar"),
                mode="billing",
                pay_label=new_pay_lbl,
                method_label=new_method,
                final_amount=final_total_str,
                is_paid=(new_pay_db == "Paid"),
                parts_str=format_sar(parts_v),
                labor_str=format_sar(labor_v),
                discount_str=format_sar(disc_v),
                vat_str=format_sar(vat_v),
            )

# ==========================================
# 3. المدير / Manager
# ==========================================
with tab_mgr:
    st.subheader(t["mgr_title"])

    if not st.session_state.manager_unlocked:
        st.warning(t["mgr_warn"])
        entered_pin = st.text_input(t["pin_lbl"], type="password", placeholder=t["pin_ph"], key="mgr_pin_input")
        if st.button(t["unlock_btn"], type="primary", key="mgr_unlock_btn"):
            if entered_pin.strip() == MANAGER_PIN:
                st.session_state.manager_unlocked = True
                st.success(t["pin_ok"])
                st.rerun()
            else:
                st.error(t["pin_err"])
    else:
        if st.button(t["lock_btn"], key="mgr_lock_btn"):
            st.session_state.manager_unlocked = False
            st.rerun()

        st.markdown("---")
        st.caption(t["mgr_caption"])

        if df_all.empty:
            st.info(t["no_tickets"])
            if st.button(t["load_demo"], type="primary", key="mgr_empty_demo"):
                load_demo_data()
                st.rerun()
        else:
            total_rev_all = sum(parse_sar_amount(x) for x in df_all["cost_est"])
            collected_rev_all = sum(
                parse_sar_amount(r["cost_est"]) for _, r in df_all.iterrows() if r.get("pay_code") == "Paid"
            )
            total_parts_all = sum(parse_sar_amount(x) for x in df_all["parts_cost"])
            paid_parts_all = sum(
                parse_sar_amount(r["parts_cost"]) for _, r in df_all.iterrows() if r.get("pay_code") == "Paid"
            )
            net_profit_collected = max(0.0, collected_rev_all - paid_parts_all)
            overdue_cnt = len(df_all[df_all["del_state"] == "overdue"])

            m1, m2, m3 = st.columns(3)
            m1.metric(t["m_total"], len(df_all))
            m2.metric(t["m_overdue"], overdue_cnt)
            m3.metric(t["m_total_rev"], format_sar(total_rev_all))

            m4, m5, m6 = st.columns(3)
            m4.metric(t["m_collected_rev"], format_sar(collected_rev_all))
            m5.metric(t["m_parts_total"], format_sar(total_parts_all))
            m6.metric(t["m_net_profit"], format_sar(net_profit_collected))

            repeated_sn = df_all["device_sn"].value_counts()
            repeated_sn = repeated_sn[repeated_sn > 1]
            if not repeated_sn.empty:
                items_txt = ", ".join([f"{sn} ({cnt} {t['rep_times']})" for sn, cnt in repeated_sn.items()])
                st.warning(t["rep_sn"] + items_txt)

            c_ch1, c_ch2 = st.columns(2)
            with c_ch1:
                st.markdown(t["chart_stage"])
                st.bar_chart(df_all["stage_disp"].value_counts(), color="#4f46e5")
            with c_ch2:
                st.markdown(t["chart_tech"])
                st.bar_chart(df_all["technician_name"].value_counts(), color="#7c3aed")

            st.markdown("---")
            st.markdown(t["mgr_all_inv_sec"])
            with st.container(border=True):
                ac_b1, ac_b2, ac_b3 = st.columns(3)
                with ac_b1:
                    if st.button(t["mgr_all_inv_show"], type="primary", key="mgr_show_all_inv_btn"):
                        st.session_state.show_mgr_all_invoice = True
                        st.rerun()
                with ac_b2:
                    if st.session_state.show_mgr_all_invoice and st.button(t["mgr_all_inv_hide"], key="mgr_hide_all_inv_btn"):
                        st.session_state.show_mgr_all_invoice = False
                        st.rerun()
                with ac_b3:
                    csv_export = df_all.drop(
                        columns=["stage_code", "pay_code", "stage_disp", "pay_disp", "del_state", "priority"],
                        errors="ignore",
                    ).to_csv(index=False).encode("utf-8-sig")
                    st.download_button(
                        label=t["mgr_export_csv"],
                        data=csv_export,
                        file_name=f"helpdesk_tickets_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv",
                        use_container_width=True,
                        key="mgr_csv_dl",
                    )

                if st.session_state.show_mgr_all_invoice:
                    render_all_customers_single_invoice(df_all, is_rtl=(st.session_state.lang == "ar"))

            st.markdown("---")
            st.markdown(t["mgr_edit_sec"])

            mgr_all_ids = df_all["ticket_id"].tolist()
            mgr_def_idx = 0
            if st.session_state.current_ticket_id in mgr_all_ids:
                mgr_def_idx = mgr_all_ids.index(st.session_state.current_ticket_id)

            def fmt_mgr_ticket(tid):
                r = df_all[df_all["ticket_id"] == tid].iloc[0]
                return f"{r['customer_name']} | {r['ticket_id']} — {r['stage_disp']} ({r['pay_disp']})"

            with st.container(border=True):
                edit_tid = st.selectbox(
                    t["mgr_pick_edit"],
                    mgr_all_ids,
                    index=mgr_def_idx,
                    format_func=fmt_mgr_ticket,
                    key="mgr_edit_selector",
                )

                if st.session_state.mgr_last_picked_tid != edit_tid:
                    st.session_state.mgr_last_picked_tid = edit_tid
                    st.session_state.current_ticket_id = edit_tid
                    st.session_state.show_mgr_card = False

                erow = df_all[df_all["ticket_id"] == edit_tid].iloc[0].to_dict()
                ek = edit_tid

                ec1, ec2 = st.columns(2)
                with ec1:
                    ed_cust = st.text_input(t["cust_name"], value=str(erow.get("customer_name") or ""), key=f"ed_cust_{ek}")
                    ed_phone = st.text_input(t["mobile"], value=str(erow.get("customer_phone") or ""), key=f"ed_phone_{ek}")
                    ed_sn = st.text_input(t["sn"], value=str(erow.get("device_sn") or ""), key=f"ed_sn_{ek}")
                with ec2:
                    ed_staff = st.text_input(t["rec_staff"], value=str(erow.get("reception_staff") or ""), key=f"ed_staff_{ek}")
                    ed_tech = st.text_input(t["tech_lbl"], value=str(erow.get("technician_name") or "فهد المطيري"), key=f"ed_tech_{ek}")
                    ed_specs = st.text_input(t["mgr_specs_lbl"], value=str(erow.get("device_specs") or ""), key=f"ed_specs_{ek}")

                ec3, ec4, ec5 = st.columns(3)
                with ec3:
                    stage_idx_now = {"Reception": 0, "Maintenance": 1, "Billing": 2}.get(erow.get("stage_code", "Reception"), 0)
                    ed_stage_lbl = st.selectbox(t["mgr_stage_lbl"], t["stage_opts"], index=stage_idx_now, key=f"ed_stage_{ek}")
                    ed_stage_db = {
                        "الاستقبال": "Reception", "الصيانة": "Maintenance", "الحساب": "Billing",
                        "Reception": "Reception", "Maintenance": "Maintenance", "Billing": "Billing"
                    }[ed_stage_lbl]
                with ec4:
                    ed_cost = st.text_input(t["mgr_cost_lbl"], value=str(erow.get("cost_est") or "0 SAR"), key=f"ed_cost_{ek}")
                with ec5:
                    pay_idx_now = 1 if erow.get("pay_code") == "Paid" else 0
                    ed_pay_lbl = st.selectbox(t["pay_status"], t["pay_opts"], index=pay_idx_now, key=f"ed_pay_{ek}")
                    ed_pay_db = "Paid" if ed_pay_lbl == t["pay_opts"][1] else "Unpaid"

                ed_issue = st.text_input(t["init_note"], value=str(erow.get("customer_issue") or ""), key=f"ed_issue_{ek}")
                ed_rep = st.text_input(t["mgr_rep_lbl"], value=str(erow.get("repaired_text") or ""), key=f"ed_rep_{ek}")
                ed_dec = st.text_input(t["mgr_decision_lbl"], value=str(erow.get("decision") or ""), key=f"ed_dec_{ek}")
                ed_notes = st.text_area(t["mgr_notes_lbl"], value=str(erow.get("tech_notes") or ""), key=f"ed_notes_{ek}")

                if st.button(t["mgr_save_edit_btn"], type="primary", key=f"mgr_save_edit_submit_{ek}"):
                    mgr_hist = append_history(
                        erow.get("status_history", "[]"),
                        t["depts"][3],
                        f"تعديل إداري -> القسم: {ed_stage_lbl} | الفني: {ed_tech.strip()} | الدفع: {ed_pay_lbl}"
                    )
                    cursor.execute("""
                        UPDATE tickets
                        SET customer_name = ?, reception_staff = ?, customer_phone = ?,
                            device_sn = ?, device_specs = ?, customer_issue = ?,
                            repaired_text = ?, decision = ?, stage = ?,
                            payment_status = ?, technician_name = ?, cost_est = ?,
                            tech_notes = ?, status_history = ?
                        WHERE ticket_id = ?
                    """, (
                        ed_cust.strip(),
                        ed_staff.strip(),
                        ed_phone.strip(),
                        ed_sn.strip(),
                        ed_specs.strip(),
                        ed_issue.strip(),
                        ed_rep.strip(),
                        ed_dec.strip(),
                        ed_stage_db,
                        ed_pay_db,
                        ed_tech.strip(),
                        ed_cost.strip(),
                        ed_notes.strip(),
                        mgr_hist,
                        edit_tid,
                    ))
                    conn.commit()
                    st.session_state.flash_notice = t["mgr_saved_edit_msg"].format(tid=edit_tid, stage=ed_stage_lbl)
                    st.rerun()

                mgr_card_mode_lbl = st.selectbox(t["mgr_preview_type"], t["mgr_preview_opts"], key=f"mgr_card_mode_{ek}")
                is_bill_preview = (mgr_card_mode_lbl == t["mgr_preview_opts"][0])

                preview_row = dict(erow)
                preview_row["customer_name"] = ed_cust.strip()
                preview_row["customer_phone"] = ed_phone.strip()
                preview_row["reception_staff"] = ed_staff.strip()
                preview_row["technician_name"] = ed_tech.strip()
                preview_row["device_sn"] = ed_sn.strip()
                preview_row["device_specs"] = ed_specs.strip()
                preview_row["customer_issue"] = ed_issue.strip()
                preview_row["repaired_text"] = ed_rep.strip()

                mc1, mc2 = st.columns(2)
                with mc1:
                    if st.button(t["mgr_show_card_btn"], key=f"mgr_show_single_card_btn_{ek}"):
                        st.session_state.show_mgr_card = True
                        st.rerun()
                with mc2:
                    if st.session_state.show_mgr_card and st.button(t["mgr_hide_card_btn"], key=f"mgr_hide_single_card_btn_{ek}"):
                        st.session_state.show_mgr_card = False
                        st.rerun()

                if st.session_state.show_mgr_card:
                    render_unified_document_card(
                        preview_row,
                        ed_stage_lbl,
                        is_rtl=(st.session_state.lang == "ar"),
                        mode="billing" if is_bill_preview else "tracking",
                        pay_label=ed_pay_lbl,
                        method_label=str(erow.get("payment_method") or "-"),
                        final_amount=ed_cost.strip(),
                        is_paid=(ed_pay_db == "Paid"),
                    )

            st.markdown("---")
            st.markdown(t["mgr_add_sec"])
            with st.container(border=True):
                ac1, ac2 = st.columns(2)
                with ac1:
                    add_cust = st.text_input(t["cust_name"], "عميل جديد", key="add_cust")
                    add_phone = st.text_input(t["mobile"], "0500000000", key="add_phone")
                    add_sn = st.text_input(t["sn"], "SN-900100", key="add_sn")
                with ac2:
                    add_staff = st.text_input(t["rec_staff"], "سالم الدوسري", key="add_staff")
                    add_stage_lbl = st.selectbox(t["mgr_target_stage"], t["stage_opts"], index=1, key="add_stage")
                    add_cost = st.text_input(t["mgr_cost_lbl"], "150 SAR", key="add_cost")

                lang_brands_map = DEVICE_BRANDS[st.session_state.lang]
                add_dtype = st.selectbox(t["dev_type"], list(lang_brands_map.keys()), key="add_dtype")
                add_brand = st.selectbox(t["brand"], lang_brands_map[add_dtype], key="add_brand")
                add_specs = st.text_input(t["mgr_specs_lbl"], "128 GB | Android | 2 yrs", key="add_specs")
                add_issue = st.text_input(t["init_note"], "وصف المشكلة من العميل", key="add_issue")
                add_dec = st.text_input(t["mgr_decision_lbl"], "إصلاح عطل / استبدال قطعة", key="add_dec")

                if st.button(t["mgr_create_btn"], key="mgr_create_submit"):
                    new_mgr_tid = generate_unique_ticket_id()
                    add_stage_db = {
                        "الاستقبال": "Reception", "الصيانة": "Maintenance", "الحساب": "Billing",
                        "Reception": "Reception", "Maintenance": "Maintenance", "Billing": "Billing"
                    }[add_stage_lbl]
                    new_hist = append_history("[]", t["depts"][3], f"إنشاء تذكرة من لوحة المدير في قسم {add_stage_lbl}")
                    cursor.execute("""
                        INSERT INTO tickets (
                            ticket_id, customer_name, reception_staff, customer_phone, device_sn,
                            device_type, brand, device_specs, customer_issue, repaired_text,
                            tech_notes, priority, decision, stage, payment_status, payment_method,
                            ticket_date, technician_name, cost_est, status_history,
                            expected_delivery, discount_val, vat_included, qa_checks,
                            parts_cost, labor_cost
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        new_mgr_tid,
                        add_cust.strip(),
                        add_staff.strip(),
                        add_phone.strip(),
                        add_sn.strip(),
                        add_dtype,
                        add_brand,
                        add_specs.strip(),
                        add_issue.strip(),
                        t["repaired_empty_msg"],
                        "Created from Manager dashboard.",
                        "",
                        add_dec.strip(),
                        add_stage_db,
                        "Unpaid",
                        "لم يُحدد بعد",
                        str(datetime.now().date()),
                        "فهد المطيري",
                        add_cost.strip(),
                        new_hist,
                        str((datetime.now() + timedelta(days=2)).date()),
                        "0",
                        "1",
                        "[]",
                        "0",
                        str(parse_sar_amount(add_cost)),
                    ))
                    conn.commit()
                    st.session_state.current_ticket_id = new_mgr_tid
                    st.session_state.mgr_last_picked_tid = new_mgr_tid
                    st.session_state.flash_notice = t["mgr_created_msg"].format(tid=new_mgr_tid, stage=add_stage_lbl)
                    st.rerun()

            st.markdown("---")
            search_q = st.text_input(t["search_lbl"], key="mgr_search_q")
            f1, f2 = st.columns(2)
            mgr_stage = f1.selectbox(t["filt_dept"], [t["all_opt"]] + sorted(df_all["stage_disp"].unique().tolist()), key="mgr_filt_stg")
            mgr_pay = f2.selectbox(t["filt_pay"], [t["all_opt"]] + sorted(df_all["pay_disp"].unique().tolist()), key="mgr_filt_pay")

            mgr_df = df_all.copy()
            if search_q:
                mask = (
                    mgr_df["ticket_id"].str.contains(search_q, case=False, na=False)
                    | mgr_df["customer_name"].str.contains(search_q, case=False, na=False)
                    | mgr_df["reception_staff"].str.contains(search_q, case=False, na=False)
                    | mgr_df["customer_phone"].str.contains(search_q, case=False, na=False)
                    | mgr_df["device_sn"].str.contains(search_q, case=False, na=False)
                )
                mgr_df = mgr_df[mask]
            if mgr_stage != t["all_opt"]:
                mgr_df = mgr_df[mgr_df["stage_disp"] == mgr_stage]
            if mgr_pay != t["all_opt"]:
                mgr_df = mgr_df[mgr_df["pay_disp"] == mgr_pay]

            st.dataframe(
                mgr_df.drop(
                    columns=["stage_code", "pay_code", "stage_disp", "pay_disp", "del_state", "priority"],
                    errors="ignore",
                ),
                use_container_width=True,
            )

            mgr_labels = [f"{r['ticket_id']} | {r['customer_name']} ({r['device_type']})" for _, r in df_all.iterrows()]
            del_choice = st.selectbox(t["pick_del"], mgr_labels, key="mgr_del_sel")
            del_id = del_choice.split(" | ")[0].strip()

            if st.button(t["del_btn"], key="mgr_del_btn"):
                cursor.execute("DELETE FROM tickets WHERE ticket_id = ?", (del_id,))
                conn.commit()
                st.session_state.flash_notice = t["del_msg"].format(tid=del_id)
                st.rerun()

            if st.button(t["add_demo"], key="mgr_add_demo_btn"):
                load_demo_data()
                st.rerun()

            if st.button(t["clear_all"], key="mgr_clear_all_btn"):
                cursor.execute("DELETE FROM tickets")
                conn.commit()
                st.rerun()

# ==========================================
# 4. نبذة عن الموقع / About
# ==========================================
with tab_about:
    st.subheader(t["about_title"])
    st.write(t["about_desc"])

    with st.container(border=True):
        st.markdown(t["mgr_creds_title"])
        st.write(t["mgr_pin_line"].format(pin=MANAGER_PIN))
        st.caption(t["mgr_pin_hint"])

    with st.container(border=True):
        st.markdown(t["feats_title"])
        for item in t["feats"]:
            st.markdown(item)