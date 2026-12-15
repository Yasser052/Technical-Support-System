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
    page_title=(
        "نظام إدارة مركز الصيانة والدعم الفني"
        if st.session_state.lang == "ar"
        else "IT Helpdesk & Maintenance System"
    ),
    page_icon="🏢",
    layout="centered",
    initial_sidebar_state="collapsed",
)

MANAGER_PIN = "MGR-2026"

TECH_OPTIONS_BY_LANG = {
    "ar": [
        "فهد المطيري",
        "خالد الشمري",
        "عبدالله الحربي",
        "مشاري العتيبي",
        "فني آخر (اكتب الاسم)",
    ],
    "en": [
        "Fahad Al-Mutairi",
        "Khaled Al-Shammari",
        "Abdullah Al-Harbi",
        "Mishari Al-Otaibi",
        "Other Technician (Type Name)",
    ],
}

AR_TO_EN_EXACT = {
    "جوال ذكي": "Smartphone",
    "جوال (Smartphone)": "Smartphone",
    "آيباد / جهاز لوحي": "iPad / Tablet",
    "آيباد / جهاز لوحي (iPad / Tablet)": "iPad / Tablet",
    "لابتوب": "Laptop",
    "لابتوب (Laptop)": "Laptop",
    "كمبيوتر مكتبي": "Desktop PC",
    "كمبيوتر مكتبي (Desktop PC)": "Desktop PC",
    "تجميع خاص": "Custom PC",
    "تجميع خاص (Custom PC)": "Custom PC",
    "أخرى": "Other",
    "قرص صلب تقليدي": "HDD",
    "HDD تقليدي": "HDD",
    "قرص تخزين سريع": "SATA SSD",
    "قرص تخزين فائق السرعة": "NVMe M.2 SSD",
    "نظام آيفون": "iOS / iPadOS",
    "نظام أندرويد": "Android",
    "نظام هواوي": "HarmonyOS",
    "نظام ويندوز": "Windows",
    "نقدي": "Cash",
    "نقدي (Cash)": "Cash",
    "مدى": "Mada",
    "مدى (Mada)": "Mada",
    "بطاقة ائتمان / أبل باي": "Credit Card / Apple Pay",
    "بطاقة ائتمان / Apple Pay": "Credit Card / Apple Pay",
    "تحويل بنكي": "Bank Transfer",
    "لم يُحدد بعد": "Not specified yet",
    "لم يُسجل عمل الفني بعد": "No technician work logged yet",
    "لم يُسجل بعد": "Not logged yet",
    "قيد الانتظار": "Pending",
    "إصلاح عطل / استبدال قطعة": "Part Replacement / Repair",
    "صيانة برمجية ونظام": "OS & Software Fix",
    "صيانة وقائية وتنظيف": "Preventive Maintenance & Cleaning",
    "توصية باستبدال الجهاز": "Device Replacement Recommended",
    "فهد المطيري": "Fahad Al-Mutairi",
    "خالد الشمري": "Khaled Al-Shammari",
    "عبدالله الحربي": "Abdullah Al-Harbi",
    "مشاري العتيبي": "Mishari Al-Otaibi",
    "سالم الدوسري": "Salem Al-Dosari",
    "ريما القحطاني": "Reema Al-Qahtani",
    "عمر الزهراني": "Omar Al-Zahrani",
    "لينا الشهري": "Lina Al-Shehri",
    "عميل جديد": "New Customer",
    "فحص الشحن والبطارية": "Charging & Battery Test",
    "اختبار الشاشة واللمس": "Display & Touch Test",
    "اختبار الكاميرا والصوت": "Camera & Audio Test",
    "اختبار الشبكة والواي فاي": "Cellular & Wi-Fi Test",
    "تنظيف الجهاز وإزالة البصمات": "Device Cleaning & Sanitization",
    "كسر في الشاشة / اللمس": "Cracked Screen / Touch Issue",
    "ضعف أو تلف البطارية": "Weak / Faulty Battery",
    "عطل في منفذ الشحن": "Charging Port Issue",
    "بطء النظام / فورمات وبرمجة": "OS Slow / Software Format",
    "ارتفاع الحرارة وتنظيف داخلي": "Overheating & Internal Cleaning",
    "الجهاز لا يعمل نهائياً": "Device Not Powering On",
    "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني.": "Registered at reception pending technical inspection.",
    "وصف المشكلة من العميل": "Reported device issue",
    "تم الإنشاء من لوحة المدير.": "Created from Manager dashboard.",
    "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.": "Battery drains within two hours and shuts down unexpectedly at 25%.",
    "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.": "Replaced degraded battery with an OEM unit and calibrated charging cycle.",
    "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.": "Tested after repair; charging efficiency verified at 100%.",
    "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.": "Wi-Fi disconnects frequently and applications launch slowly.",
    "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.": "Inspecting wireless adapter and updating system drivers.",
    "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.": "Clicking noise from inside chassis and fails to boot into OS.",
    "تم فحص القرص الميكانيكي (Bad Sectors) ويوصى بالترقية إلى SSD.": "Mechanical hard drive has bad sectors; SSD upgrade recommended.",
    "الاستقبال": "Reception",
    "الصيانة": "Maintenance",
    "الحساب": "Billing",
    "المدير": "Manager",
    "غير مدفوع": "Unpaid",
    "مدفوع": "Paid",
}

EN_TO_AR_EXACT = {
    "Smartphone": "جوال ذكي",
    "iPad / Tablet": "آيباد / جهاز لوحي",
    "Laptop": "لابتوب",
    "Desktop PC": "كمبيوتر مكتبي",
    "Custom PC": "تجميع خاص",
    "Other": "أخرى",
    "HDD": "قرص صلب تقليدي",
    "SATA SSD": "قرص تخزين سريع",
    "NVMe M.2 SSD": "قرص تخزين فائق السرعة",
    "iOS / iPadOS": "نظام آيفون",
    "Android": "نظام أندرويد",
    "HarmonyOS": "نظام هواوي",
    "Windows": "نظام ويندوز",
    "Cash": "نقدي",
    "Mada": "مدى",
    "Credit Card / Apple Pay": "بطاقة ائتمان / أبل باي",
    "Bank Transfer": "تحويل بنكي",
    "Not specified yet": "لم يُحدد بعد",
    "No technician work logged yet": "لم يُسجل عمل الفني بعد",
    "Not logged yet": "لم يُسجل بعد",
    "Pending": "قيد الانتظار",
    "Part Replacement / Repair": "إصلاح عطل / استبدال قطعة",
    "OS & Software Fix": "صيانة برمجية ونظام",
    "Preventive Maintenance & Cleaning": "صيانة وقائية وتنظيف",
    "Device Replacement Recommended": "توصية باستبدال الجهاز",
    "Fahad Al-Mutairi": "فهد المطيري",
    "Khaled Al-Shammari": "خالد الشمري",
    "Abdullah Al-Harbi": "عبدالله الحربي",
    "Mishari Al-Otaibi": "مشاري العتيبي",
    "Salem Al-Dosari": "سالم الدوسري",
    "Reema Al-Qahtani": "ريما القحطاني",
    "Omar Al-Zahrani": "عمر الزهراني",
    "Lina Al-Shehri": "لينا الشهري",
    "New Customer": "عميل جديد",
    "Charging & Battery Test": "فحص الشحن والبطارية",
    "Display & Touch Test": "اختبار الشاشة واللمس",
    "Camera & Audio Test": "اختبار الكاميرا والصوت",
    "Cellular & Wi-Fi Test": "اختبار الشبكة والواي فاي",
    "Device Cleaning & Sanitization": "تنظيف الجهاز وإزالة البصمات",
    "Cracked Screen / Touch Issue": "كسر في الشاشة / اللمس",
    "Weak / Faulty Battery": "ضعف أو تلف البطارية",
    "Charging Port Issue": "عطل في منفذ الشحن",
    "OS Slow / Software Format": "بطء النظام / فورمات وبرمجة",
    "Overheating & Internal Cleaning": "ارتفاع الحرارة وتنظيف داخلي",
    "Device Not Powering On": "الجهاز لا يعمل نهائياً",
    "Registered at reception pending technical inspection.": "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني.",
    "Reported device issue": "وصف المشكلة من العميل",
    "Created from Manager dashboard.": "تم الإنشاء من لوحة المدير.",
    "Battery drains within two hours and shuts down unexpectedly at 25%.": "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.",
    "Replaced degraded battery with an OEM unit and calibrated charging cycle.": "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.",
    "Tested after repair; charging efficiency verified at 100%.": "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.",
    "Wi-Fi disconnects frequently and applications launch slowly.": "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.",
    "Inspecting wireless adapter and updating system drivers.": "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.",
    "Clicking noise from inside chassis and fails to boot into OS.": "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.",
    "Mechanical hard drive has bad sectors; SSD upgrade recommended.": "تم فحص القرص الميكانيكي ويوصى بالترقية إلى قرص تخزين سريع.",
    "Reception": "الاستقبال",
    "Maintenance": "الصيانة",
    "Billing": "الحساب",
    "Manager": "المدير",
    "Unpaid": "غير مدفوع",
    "Paid": "مدفوع",
}

PHRASE_PAIRS_AR_EN = [
    ("تم استبدال", "Replaced"),
    ("تم تغيير", "Replaced"),
    ("تم إصلاح", "Repaired"),
    ("تم تنظيف", "Cleaned"),
    ("تم تحديث", "Updated"),
    ("تم فحص", "Tested"),
    ("تم اختبار", "Tested"),
    ("تغيير المعجون الحراري", "replaced thermal paste"),
    ("المعجون الحراري", "thermal paste"),
    ("منفذ الشحن", "charging port"),
    ("قاعدة الشحن", "charging port"),
    ("اللوحة الأم", "motherboard"),
    ("لوحة المفاتيح", "keyboard"),
    ("الشاشة واللمس", "screen and touch"),
    ("الشاشة", "screen"),
    ("شاشة", "screen"),
    ("البطارية", "battery"),
    ("بطارية", "battery"),
    ("المروحة", "cooling fan"),
    ("مروحة", "cooling fan"),
    ("السماعة", "speaker"),
    ("الكاميرا", "camera"),
    ("الواي فاي", "Wi-Fi"),
    ("الشبكة", "network"),
    ("النظام", "system"),
    ("فورمات", "OS format"),
    ("برمجة", "software setup"),
    ("كسر في", "cracked"),
    ("عطل في", "fault in"),
    ("مشكلة في", "issue with"),
    ("لا يعمل", "not working"),
    ("لا يشحن", "not charging"),
    ("ارتفاع الحرارة", "overheating"),
    ("الجهاز", "device"),
    ("أحمد", "Ahmed"),
    ("محمد", "Mohammed"),
    ("سارة", "Sara"),
    ("نورة", "Noura"),
    ("علي", "Ali"),
    ("ياسر", "Yasser"),
    ("خالد", "Khaled"),
    ("فهد", "Fahad"),
    ("عبدالله", "Abdullah"),
    ("ريما", "Reema"),
    ("عمر", "Omar"),
    ("لينا", "Lina"),
    ("سالم", "Salem"),
]

SORTED_AR_EXACT = sorted(AR_TO_EN_EXACT.items(), key=lambda x: len(x[0]), reverse=True)
SORTED_EN_EXACT = sorted(EN_TO_AR_EXACT.items(), key=lambda x: len(x[0]), reverse=True)
SORTED_PHRASES_AR_EN = sorted(PHRASE_PAIRS_AR_EN, key=lambda x: len(x[0]), reverse=True)
SORTED_PHRASES_EN_AR = sorted(PHRASE_PAIRS_AR_EN, key=lambda x: len(x[1]), reverse=True)
GENERIC_CUSTOMER_NAMES = {"عميل جديد", "new customer", "-", ""}


def normalize_digits(text):
    if text is None:
        return ""
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    return str(text).translate(trans)


def normalize_phone_key(phone_str):
    digits = re.sub(r"\D", "", normalize_digits(phone_str))
    if not digits:
        return ""
    if digits.startswith("00966") and len(digits) >= 14:
        digits = digits[5:]
    elif digits.startswith("966") and len(digits) >= 12:
        digits = digits[3:]
    if digits.startswith("05") and len(digits) == 10:
        return digits[1:]
    if digits.startswith("5") and len(digits) == 9:
        return digits
    return digits


def normalize_sn_key(sn_str):
    cleaned = re.sub(r"[\s\-_]+", "", normalize_digits(sn_str)).upper()
    return "" if cleaned in {"", "SN"} else cleaned


@st.cache_data(max_entries=2048, show_spinner=False)
def tr_val(val, lang):
    if val is None:
        return "-"
    s = str(val)
    if not s.strip():
        return s

    exact_map = AR_TO_EN_EXACT if lang == "en" else EN_TO_AR_EXACT
    if s in exact_map:
        return exact_map[s]

    out = s
    if lang == "en":
        out = out.replace("[فحص الجودة:", "[QA:")
        out = re.sub(r"(\d+)\s*(سنوات|سنة)", r"\1 yrs", out)
        out = re.sub(r"(\d+)\s*جيجابايت", r"\1 GB", out)
        out = re.sub(r"(\d+)\s*تيرابايت", r"\1 TB", out)
        out = re.sub(r"([\d.,]+)\s*ر\.س", r"\1 SAR", out)
    else:
        out = out.replace("[QA:", "[فحص الجودة:")
        out = re.sub(r"\b(\d+)\s*yrs?\b", r"\1 سنوات", out)
        out = re.sub(r"\b(\d+)\s*GB\b", r"\1 جيجابايت", out)
        out = re.sub(r"\b(\d+)\s*TB\b", r"\1 تيرابايت", out)
        out = re.sub(r"([\d.,]+)\s*SAR\b", r"\1 ر.س", out)

    pairs = SORTED_AR_EXACT if lang == "en" else SORTED_EN_EXACT
    for k, v in pairs:
        if k in out:
            out = out.replace(k, v)

    if lang == "en" and re.search(r"[\u0600-\u06FF]", out):
        for ar_p, en_p in SORTED_PHRASES_AR_EN:
            if ar_p in out:
                out = out.replace(ar_p, en_p)
    elif lang == "ar" and re.search(r"[A-Za-z]", out):
        for ar_p, en_p in SORTED_PHRASES_EN_AR:
            out = re.sub(rf"\b{re.escape(en_p)}\b", ar_p, out, flags=re.IGNORECASE)

    return out


def normalize_name_variants(name_str):
    raw = " ".join(str(name_str or "").strip().split()).lower()
    if not raw or raw in GENERIC_CUSTOMER_NAMES:
        return set()
    variants = {raw}
    ar_v = " ".join(tr_val(name_str, "ar").strip().split()).lower()
    en_v = " ".join(tr_val(name_str, "en").strip().split()).lower()
    if ar_v and ar_v not in GENERIC_CUSTOMER_NAMES:
        variants.add(ar_v)
    if en_v and en_v not in GENERIC_CUSTOMER_NAMES:
        variants.add(en_v)
    return variants


def detect_returning_tickets(df_records, cust_name, cust_phone, dev_sn, lang):
    if df_records.empty:
        return pd.DataFrame(), []

    in_name_vars = normalize_name_variants(cust_name)
    in_phone_key = normalize_phone_key(cust_phone)
    in_sn_key = normalize_sn_key(dev_sn)

    if not in_name_vars and not in_phone_key and not in_sn_key:
        return pd.DataFrame(), []

    matched_indices = []
    reasons_set = set()

    for idx, r in df_records.iterrows():
        row_matched = False
        if in_phone_key and normalize_phone_key(r.get("customer_phone")) == in_phone_key:
            row_matched = True
            reasons_set.add("رقم الجوال" if lang == "ar" else "Mobile Number")
        if in_sn_key and normalize_sn_key(r.get("device_sn")) == in_sn_key:
            row_matched = True
            reasons_set.add("الرقم التسلسلي" if lang == "ar" else "Serial Number")
        if in_name_vars and (normalize_name_variants(r.get("customer_name")) & in_name_vars):
            row_matched = True
            reasons_set.add("اسم العميل" if lang == "ar" else "Customer Name")
        if row_matched:
            matched_indices.append(idx)

    if not matched_indices:
        return pd.DataFrame(), []

    return df_records.loc[matched_indices].copy(), sorted(reasons_set)


@st.cache_data(max_entries=1024, show_spinner=False)
def tr_history_item(item, lang):
    s = str(item or "")
    m = re.match(r"^(\[[^\]]+\])\s*([^:]+):\s*(.*)$", s)
    if not m:
        return tr_val(s, lang)

    stamp, actor, body = m.group(1), m.group(2).strip(), m.group(3).strip()
    actor_tr = tr_val(actor, lang)

    if lang == "en":
        body = body.replace("تم تسجيل الجهاز وإصدار إيصال متابعة.", "Device checked in and tracking receipt issued.")
        body = body.replace("تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة.", "Battery replaced, repair documented, and QA checklist passed.")
        body = body.replace("تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية.", "Payment confirmed via Mada and final tax invoice issued.")
        body = body.replace("الجهاز قيد الفحص الفني.", "Device under technical diagnosis.")
        body = body.replace("تم تحويل التذكرة إلى قسم الصيانة للفحص.", "Ticket routed to Maintenance for inspection.")
        body = body.replace("تم فتح التذكرة وإصدار إيصال متابعة ->", "Ticket opened & tracking receipt issued ->")
        body = body.replace("(الفني:", "(Technician:")
        body = body.replace("الفني (", "Technician (")
        body = body.replace("| التكلفة:", "| Cost:")
        body = body.replace("حالة الدفع:", "Payment:")
        body = body.replace("— الإجمالي شامل الضريبة:", "— Grand Total incl. VAT:")
        body = body.replace("تعديل إداري -> القسم:", "Admin update -> Stage:")
        body = body.replace("| الفني:", "| Tech:")
        body = body.replace("| الدفع:", "| Payment:")
        body = body.replace("إنشاء تذكرة من لوحة المدير في قسم", "Created from Manager dashboard in")
    else:
        body = body.replace("Device checked in and tracking receipt issued.", "تم تسجيل الجهاز وإصدار إيصال متابعة.")
        body = body.replace("Battery replaced, repair documented, and QA checklist passed.", "تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة.")
        body = body.replace("Payment confirmed via Mada and final tax invoice issued.", "تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية.")
        body = body.replace("Device under technical diagnosis.", "الجهاز قيد الفحص الفني.")
        body = body.replace("Ticket routed to Maintenance for inspection.", "تم تحويل التذكرة إلى قسم الصيانة للفحص.")
        body = body.replace("Ticket opened & tracking receipt issued ->", "تم فتح التذكرة وإصدار إيصال متابعة ->")
        body = body.replace("(Technician:", "(الفني:")
        body = body.replace("Technician (", "الفني (")
        body = body.replace("| Cost:", "| التكلفة:")
        body = body.replace("Payment:", "حالة الدفع:")
        body = body.replace("— Grand Total incl. VAT:", "— الإجمالي شامل الضريبة:")
        body = body.replace("Admin update -> Stage:", "تعديل إداري -> القسم:")
        body = body.replace("| Tech:", "| الفني:")
        body = body.replace("| Payment:", "| الدفع:")
        body = body.replace("Created from Manager dashboard in", "إنشاء تذكرة من لوحة المدير في قسم")

    body_tr = tr_val(body, lang)
    return f"{stamp} {actor_tr}: {body_tr}"


@st.cache_resource
def get_db_connection():
    connection = sqlite3.connect(
        "enterprise_helpdesk_lena_fix_v1.db",
        timeout=30.0,
        check_same_thread=False,
    )
    connection.execute("PRAGMA journal_mode=WAL;")
    connection.execute("PRAGMA synchronous=NORMAL;")
    cur = connection.cursor()
    cur.execute("""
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
    new_columns = {
        "expected_delivery": "''",
        "discount_val": "'0'",
        "vat_included": "'1'",
        "qa_checks": "'[]'",
        "parts_cost": "'0'",
        "labor_cost": "'0'",
    }
    cur.execute("PRAGMA table_info(tickets)")
    existing_cols = {row[1] for row in cur.fetchall()}
    for col_name, default_sql in new_columns.items():
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE tickets ADD COLUMN {col_name} TEXT DEFAULT {default_sql}")
    connection.commit()
    return connection


conn = get_db_connection()


@st.cache_data(ttl=120, show_spinner=False)
def fetch_all_tickets_df():
    return pd.read_sql_query("SELECT * FROM tickets", conn)


def invalidate_tickets_cache():
    fetch_all_tickets_df.clear()


def generate_unique_ticket_id():
    cur = conn.cursor()
    while True:
        tid = f"TK-{random.randint(10000, 99999)}"
        cur.execute("SELECT 1 FROM tickets WHERE ticket_id = ?", (tid,))
        if not cur.fetchone():
            return tid


def parse_sar_amount(val_str):
    if val_str is None:
        return 0.0
    if isinstance(val_str, (int, float)):
        return float(val_str) if not pd.isna(val_str) else 0.0
    cleaned = re.sub(r"[^\d.]", "", normalize_digits(val_str).replace(",", ""))
    try:
        return float(cleaned) if cleaned else 0.0
    except ValueError:
        return 0.0


def format_sar(num, lang=None):
    active_lang = lang or st.session_state.get("lang", "ar")
    unit = "ر.س" if active_lang == "ar" else "SAR"
    val = round(float(num or 0.0), 2)
    return f"{val:,.2f} {unit}" if val % 1 != 0 else f"{int(round(val)):,} {unit}"


def format_currency_str(val_str, lang=None):
    active_lang = lang or st.session_state.get("lang", "ar")
    if val_str is None or str(val_str).strip() == "-":
        return "-"
    amt = parse_sar_amount(val_str)
    return format_sar(amt, active_lang)


def compute_billing_totals(parts_str="0", labor_str="0", discount_str="0", apply_vat=True):
    parts_amt = max(0.0, parse_sar_amount(parts_str))
    labor_amt = max(0.0, parse_sar_amount(labor_str))
    subtotal = round(parts_amt + labor_amt, 2)
    discount = min(max(0.0, parse_sar_amount(discount_str)), subtotal)
    net_after_disc = round(max(0.0, subtotal - discount), 2)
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
    digits = re.sub(r"\D", "", normalize_digits(phone_str))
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


def render_responsive_table(df_view, is_rtl, badge_cols=None, id_cols=None):
    badge_cols = set(badge_cols or [])
    id_cols = set(id_cols or [])
    direction = "rtl" if is_rtl else "ltr"
    align = "right" if is_rtl else "left"
    e = html.escape

    headers_html = "".join(
        f'<th style="padding:10px 12px;background:#eef2ff;color:#1e1b4b;font-weight:800;'
        f'font-size:12.5px;text-align:{align};border-bottom:2px solid #c7d2fe;white-space:nowrap;">{e(str(c))}</th>'
        for c in df_view.columns
    )

    paid_set = {"مدفوع", "Paid"}
    unpaid_set = {"غير مدفوع", "Unpaid"}
    stage_set = {"الاستقبال", "الصيانة", "الحساب", "Reception", "Maintenance", "Billing"}

    rows_html = []
    for idx, (_, r) in enumerate(df_view.iterrows()):
        bg = "#ffffff" if idx % 2 == 0 else "#f8fafc"
        cells = []
        for col in df_view.columns:
            val_s = str(r[col] if pd.notna(r[col]) else "-")
            if col in id_cols:
                cell_inner = (
                    f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;'
                    f'padding:2px 9px;border-radius:999px;font-weight:700;font-size:12px;white-space:nowrap;">'
                    f'{e(val_s)}</span>'
                )
            elif col in badge_cols:
                if val_s in paid_set:
                    b_bg, b_fg, b_bd = "#dcfce7", "#15803d", "#86efac"
                elif val_s in unpaid_set:
                    b_bg, b_fg, b_bd = "#fef3c7", "#b45309", "#fcd34d"
                elif val_s in stage_set:
                    b_bg, b_fg, b_bd = "#f1f5f9", "#334155", "#cbd5e1"
                else:
                    b_bg, b_fg, b_bd = "#eef2ff", "#4338ca", "#c7d2fe"
                cell_inner = (
                    f'<span style="background:{b_bg};color:{b_fg};border:1px solid {b_bd};'
                    f'padding:2px 10px;border-radius:999px;font-weight:700;font-size:11.5px;white-space:nowrap;">'
                    f'{e(val_s)}</span>'
                )
            else:
                cell_inner = e(val_s)

            cells.append(
                f'<td style="padding:9px 12px;border-bottom:1px solid #e2e8f0;color:#0f172a;'
                f'font-size:12.5px;text-align:{align};vertical-align:middle;">{cell_inner}</td>'
            )
        rows_html.append(f'<tr style="background:{bg};">{"".join(cells)}</tr>')

    table_html = (
        f'<div dir="{direction}" style="width:100%;overflow-x:auto;border:1px solid #cbd5e1;'
        f'border-radius:12px;background:#ffffff;box-shadow:0 2px 8px rgba(15,23,42,0.04);margin-bottom:10px;">'
        f'<table style="width:100%;border-collapse:collapse;direction:{direction};text-align:{align};">'
        f'<thead><tr>{headers_html}</tr></thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        f'</table>'
        f'</div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)


def render_distribution_bars(series_counts, title_md, bar_color, is_rtl):
    st.markdown(title_md)
    direction = "rtl" if is_rtl else "ltr"
    align = "right" if is_rtl else "left"
    e = html.escape
    total_items = int(series_counts.sum()) if len(series_counts) > 0 else 0
    max_val = int(series_counts.max()) if len(series_counts) > 0 else 1
    max_val = max(max_val, 1)

    rows = []
    for label, count in series_counts.items():
        cnt = int(count)
        pct_bar = round((cnt / max_val) * 100, 1)
        pct_share = round((cnt / total_items) * 100) if total_items > 0 else 0
        rows.append(
            f'<div style="margin-bottom:10px;">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;font-size:12.5px;margin-bottom:4px;">'
            f'<span style="font-weight:700;color:#1e1b4b;">{e(str(label))}</span>'
            f'<span style="font-weight:700;color:{bar_color};background:#f8fafc;border:1px solid #e2e8f0;padding:1px 8px;border-radius:999px;font-size:11.5px;">{cnt} ({pct_share}%)</span>'
            f'</div>'
            f'<div style="width:100%;height:10px;background:#e2e8f0;border-radius:999px;overflow:hidden;">'
            f'<div style="width:{pct_bar}%;height:100%;background:{bar_color};border-radius:999px;"></div>'
            f'</div>'
            f'</div>'
        )

    card = (
        f'<div dir="{direction}" style="direction:{direction};text-align:{align};background:#ffffff;'
        f'border:1px solid #e2e8f0;border-radius:14px;padding:14px 16px;box-shadow:0 3px 10px rgba(15,23,42,0.04);margin-bottom:10px;">'
        f'{"".join(rows)}'
        f'</div>'
    )
    st.markdown(card, unsafe_allow_html=True)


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
    apply_vat_flag=True,
):
    direction = "rtl" if is_rtl else "ltr"
    lang = "ar" if is_rtl else "en"
    e = html.escape
    delivery_txt = str(row_dict.get("expected_delivery") or "-")

    lbl_ticket_id = "رقم التذكرة" if is_rtl else "Ticket ID"
    lbl_date = "التاريخ" if is_rtl else "Date"
    lbl_customer = "العميل" if is_rtl else "Customer"
    lbl_mobile = "الجوال" if is_rtl else "Mobile"
    lbl_device = "الجهاز" if is_rtl else "Device"
    lbl_sn = "الرقم التسلسلي" if is_rtl else "Serial No. / IMEI"
    lbl_specs = "مواصفات الجهاز" if is_rtl else "Device Specs"
    lbl_issue = "⚠️ مشكلة الجهاز" if is_rtl else "⚠️ Reported Issue"
    lbl_print = "🖨️ طباعة" if is_rtl else "🖨️ Print"

    cust_val = tr_val(row_dict.get("customer_name", "-"), lang)
    staff_val = tr_val(row_dict.get("reception_staff", "-"), lang)
    tech_val = tr_val(row_dict.get("technician_name", "-"), lang)
    dev_val = f"{tr_val(row_dict.get('device_type', '-'), lang)} - {tr_val(row_dict.get('brand', '-'), lang)}"
    specs_val = tr_val(row_dict.get("device_specs", "-"), lang)
    issue_val = tr_val(row_dict.get("customer_issue", "-"), lang)
    rep_val = tr_val(row_dict.get("repaired_text", "-"), lang)
    meth_val = tr_val(method_label, lang)

    p_num = parse_sar_amount(parts_str) if parts_str else parse_sar_amount(row_dict.get("parts_cost"))
    l_num = parse_sar_amount(labor_str) if labor_str else parse_sar_amount(row_dict.get("labor_cost"))
    d_num = parse_sar_amount(discount_str) if discount_str else parse_sar_amount(row_dict.get("discount_val"))
    _, _, _, d_calc, v_calc, grand_calc = compute_billing_totals(
        str(p_num), str(l_num), str(d_num), apply_vat_flag
    )

    passed_final_num = parse_sar_amount(final_amount)
    if (p_num > 0 or l_num > 0) and passed_final_num <= 0:
        final_amt_fmt = format_sar(grand_calc, lang)
        v_disp = format_sar(v_calc, lang)
    else:
        final_amt_fmt = format_sar(passed_final_num, lang) if final_amount else format_sar(grand_calc, lang)
        v_disp = format_sar(parse_sar_amount(vat_str), lang) if vat_str else format_sar(v_calc, lang)

    if mode == "billing":
        doc_title = "فاتورة الصيانة والدفع الضريبية" if is_rtl else "Service Tax Invoice"
        badge_bg = "#dcfce7" if is_paid else "#fef3c7"
        badge_fg = "#15803d" if is_paid else "#b45309"
        badge_border = "#86efac" if is_paid else "#fcd34d"
        badge_text = str(pay_label)
        lbl_tech = "الفني" if is_rtl else "Technician"
        lbl_work = "✅ ما عمله الفني" if is_rtl else "✅ Technician Work Done"
        lbl_parts = "قطع الغيار" if is_rtl else "Spare Parts"
        lbl_labor = "أجور الصيانة" if is_rtl else "Labor Fee"
        lbl_disc = "الخصم" if is_rtl else "Discount"
        lbl_vat = "ضريبة (15%)" if is_rtl else "VAT (15%)"
        lbl_method = "طريقة الدفع" if is_rtl else "Payment Method"
        lbl_dept_warranty = (
            f"القسم: <strong>{e(str(stage_label))}</strong> &nbsp;|&nbsp; ضمان الصيانة: <strong>30 يوم</strong>"
            if is_rtl
            else f"Department: <strong>{e(str(stage_label))}</strong> &nbsp;|&nbsp; Service Warranty: <strong>30 Days</strong>"
        )
        lbl_grand = "الإجمالي المستحق" if is_rtl else "Grand Total"

        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_tech)}</span>'
            f'<strong style="color:#1e1b4b;">{e(tech_val)}</strong></div>'
        )
        work_section = (
            f'<div style="margin-bottom:12px;">'
            f'<div style="font-weight:700;color:#065f46;font-size:12.5px;margin-bottom:5px;">{e(lbl_work)}</div>'
            f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-inline-start:4px solid #10b981;padding:10px 12px;border-radius:10px;font-size:13px;color:#064e3b;">'
            f'{e(rep_val)}</div>'
            f'</div>'
        )
        p_disp = format_sar(p_num, lang)
        l_disp = format_sar(l_num, lang)
        d_disp = format_sar(d_calc, lang)
        tax_breakdown_html = (
            f'<div style="display:flex;justify-content:space-between;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin-bottom:10px;font-size:11.5px;color:#334155;flex-wrap:wrap;gap:6px;">'
            f'<span>{e(lbl_parts)}: <strong>{e(p_disp)}</strong></span>'
            f'<span>{e(lbl_labor)}: <strong>{e(l_disp)}</strong></span>'
            f'<span>{e(lbl_disc)}: <strong>{e(d_disp)}</strong></span>'
            f'<span>{e(lbl_vat)}: <strong>{e(v_disp)}</strong></span>'
            f'</div>'
        )

        footer_html = (
            f'{tax_breakdown_html}'
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{e(lbl_method)}: <strong style="color:#e0e7ff;">{e(meth_val)}</strong></div>'
            f'<div style="color:#c7d2fe;">{lbl_dept_warranty}</div>'
            f'</div>'
            f'<div style="text-align:end;background:rgba(255,255,255,0.12);padding:7px 14px;border-radius:10px;border:1px solid rgba(255,255,255,0.2);">'
            f'<div style="font-size:11px;color:#c7d2fe;">{e(lbl_grand)}</div>'
            f'<div style="font-size:19px;font-weight:800;color:#ffffff;">{e(final_amt_fmt)}</div>'
            f'</div>'
            f'</div>'
        )
        card_height = 620
    else:
        doc_title = "إيصال استلام ومتابعة الجهاز" if is_rtl else "Device Intake & Tracking Receipt"
        badge_bg = "#eef2ff"
        badge_fg = "#4338ca"
        badge_border = "#c7d2fe"
        badge_text = str(stage_label)
        lbl_staff = "موظف الاستقبال" if is_rtl else "Receptionist"
        lbl_exp_del = "التسليم المتوقع" if is_rtl else "Expected Delivery"
        lbl_track_stg = "حالة المتابعة" if is_rtl else "Tracking Stage"
        lbl_ver_code = "رمز التحقق" if is_rtl else "Verification Code"
        ver_suffix = "تحقق" if is_rtl else "VER"

        third_cell = (
            f'<div style="background:#ffffff;padding:8px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
            f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_staff)}</span>'
            f'<strong style="color:#1e1b4b;">{e(staff_val)}</strong></div>'
        )
        work_section = ""
        footer_html = (
            f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{e(lbl_exp_del)}: <strong style="color:#a5f3fc;">{e(delivery_txt)}</strong></div>'
            f'<div style="color:#c7d2fe;">{e(lbl_track_stg)}: <strong>{e(str(stage_label))}</strong></div>'
            f'</div>'
            f'<div style="text-align:end;font-size:11.5px;color:#e0e7ff;background:rgba(255,255,255,0.1);padding:6px 12px;border-radius:8px;">'
            f'{e(lbl_ver_code)}: <strong>{e(str(row_dict.get("ticket_id", "-")))}-{ver_suffix}</strong>'
            f'</div>'
            f'</div>'
        )
        card_height = 500

    card_html = (
        f'<style>'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:transparent; color:#0f172a; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Tahoma,Arial,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:18px 20px;color:#0f172a;box-shadow:0 8px 24px rgba(30,27,75,0.08);">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:11px;margin-bottom:12px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:17.5px;font-weight:800;color:#1e1b4b;">{e(doc_title)}</div>'
        f'<div style="font-size:12px;color:#475569;margin-top:2px;">{e(lbl_ticket_id)}: <strong style="color:#4f46e5;">{e(str(row_dict.get("ticket_id", "-")))}</strong> &nbsp;|&nbsp; {e(lbl_date)}: <strong>{e(str(row_dict.get("ticket_date", "-")))}</strong></div>'
        f'</div>'
        f'<span style="background:{badge_bg};color:{badge_fg};border:1px solid {badge_border};padding:5px 14px;border-radius:999px;font-weight:700;font-size:12px;">{e(badge_text)}</span>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(2,minmax(130px,1fr));gap:8px;background:#f8fafc;border:1px solid #e2e8f0;padding:11px;border-radius:12px;margin-bottom:12px;font-size:12px;">'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_customer)}</span><strong style="color:#1e1b4b;">{e(cust_val)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_mobile)}</span><strong style="color:#1e1b4b;">{e(str(row_dict.get("customer_phone", "-")))}</strong></div>'
        f'{third_cell}'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_device)}</span><strong style="color:#1e1b4b;">{e(dev_val)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_sn)}</span><strong style="color:#4338ca;">{e(str(row_dict.get("device_sn", "-")))}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;"><span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_specs)}</span><strong style="color:#1e1b4b;">{e(specs_val)}</strong></div>'
        f'</div>'
        f'<div style="margin-bottom:10px;">'
        f'<div style="font-weight:700;color:#b45309;font-size:12.5px;margin-bottom:4px;">{e(lbl_issue)}</div>'
        f'<div style="background:#fffbeb;border:1px solid #fde68a;border-inline-start:4px solid #f59e0b;padding:9px 12px;border-radius:10px;font-size:12.5px;color:#78350f;">{e(issue_val)}</div>'
        f'</div>'
        f'{work_section}'
        f'{footer_html}'
        f'<div class="no-print" style="margin-top:12px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);color:#ffffff;border:none;padding:9px 26px;border-radius:10px;font-weight:700;cursor:pointer;font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">{e(lbl_print)}</button>'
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

    lbl_report_title = "التقرير المالي وفاتورة الإدارة الموحدة" if is_rtl else "Master Financial Report & Unified Statement"
    lbl_date = "التاريخ" if is_rtl else "Date"
    lbl_total_rec = "إجمالي السجلات" if is_rtl else "Total Records"
    lbl_empty = "لا توجد بيانات عملاء مسجلة حالياً." if is_rtl else "No customer records found."
    lbl_cust = "العميل" if is_rtl else "Customer"
    lbl_phone = "الجوال" if is_rtl else "Mobile"
    lbl_staff = "الاستقبال" if is_rtl else "Receptionist"
    lbl_tech = "الفني" if is_rtl else "Technician"
    lbl_dev = "الجهاز" if is_rtl else "Device"
    lbl_sn = "الرقم التسلسلي" if is_rtl else "S/N"
    lbl_specs = "المواصفات" if is_rtl else "Specs"
    lbl_issue = "مشكلة الجهاز" if is_rtl else "Reported Issue"
    lbl_work = "ما عمله الفني" if is_rtl else "Technician Work"
    lbl_pay = "الدفع" if is_rtl else "Payment"
    lbl_parts = "القطع" if is_rtl else "Parts"
    lbl_total = "الإجمالي" if is_rtl else "Total"
    lbl_sum_billed = "إجمالي الفواتير" if is_rtl else "Total Billed"
    lbl_sum_coll = "المحصّل فعلياً" if is_rtl else "Collected Revenue"
    lbl_sum_parts = "تكلفة القطع" if is_rtl else "Parts Cost"
    lbl_sum_net = "صافي الربح المحصّل" if is_rtl else "Collected Net Profit"
    lbl_print = "🖨️ طباعة" if is_rtl else "🖨️ Print"

    if df_src.empty:
        body_items = (
            f'<div style="padding:16px;text-align:center;color:#64748b;font-size:13.5px;">'
            f'{e(lbl_empty)}'
            f'</div>'
        )
    else:
        blocks = []
        for idx, (_, r) in enumerate(df_src.iterrows(), start=1):
            blocks.append(
                f'<div style="border:1px solid #e2e8f0;border-inline-start:4px solid #4f46e5;background:#f8fafc;border-radius:12px;padding:12px 14px;margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:7px;border-bottom:1px solid #e2e8f0;padding-bottom:6px;">'
                f'<span style="font-weight:800;color:#1e1b4b;font-size:13.5px;">{idx}. {e(lbl_cust)}: {e(tr_val(r.get("customer_name", "-"), lang))} &nbsp;|&nbsp; <span style="color:#4f46e5;">{e(str(r.get("ticket_id", "-")))}</span></span>'
                f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:2px 11px;border-radius:999px;font-size:11.5px;font-weight:700;">{e(str(r.get("stage_disp", "-")))}</span>'
                f'</div>'
                f'<div style="font-size:12px;color:#1e293b;line-height:1.75;">'
                f'<strong>{e(lbl_phone)}:</strong> {e(str(r.get("customer_phone", "-")))} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_staff)}:</strong> {e(tr_val(r.get("reception_staff", "-"), lang))} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_tech)}:</strong> {e(tr_val(r.get("technician_name", "-"), lang))}<br>'
                f'<strong>{e(lbl_dev)}:</strong> {e(tr_val(r.get("device_type", "-"), lang))} - {e(tr_val(r.get("brand", "-"), lang))} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_sn)}:</strong> {e(str(r.get("device_sn", "-")))} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_specs)}:</strong> {e(tr_val(r.get("device_specs", "-"), lang))}<br>'
                f'<strong>{e(lbl_issue)}:</strong> {e(tr_val(r.get("customer_issue", "-"), lang))}<br>'
                f'<strong>{e(lbl_work)}:</strong> {e(tr_val(r.get("repaired_text", "-"), lang))}<br>'
                f'<strong>{e(lbl_pay)}:</strong> <span style="color:#065f46;font-weight:700;">{e(str(r.get("pay_disp", "-")))}</span> ({e(tr_val(r.get("payment_method", "-"), lang))}) &nbsp;|&nbsp; '
                f'<strong>{e(lbl_parts)}:</strong> {e(format_sar(parse_sar_amount(r.get("parts_cost")), lang))} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_total)}:</strong> <span style="color:#4338ca;font-weight:800;">{e(format_currency_str(r.get("cost_est", "-"), lang))}</span>'
                f'</div>'
                f'</div>'
            )
        body_items = "".join(blocks)

    card_html = (
        f'<style>'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:transparent; color:#0f172a; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Tahoma,Arial,sans-serif;background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;padding:20px;color:#0f172a;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1.5px dashed #cbd5e1;padding-bottom:12px;margin-bottom:14px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:18px;font-weight:800;color:#1e1b4b;">{e(lbl_report_title)}</div>'
        f'<div style="font-size:12.5px;color:#475569;margin-top:2px;">{e(lbl_date)}: <strong>{e(today_str)}</strong></div>'
        f'</div>'
        f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;padding:5px 14px;border-radius:999px;font-weight:700;font-size:12.5px;">{e(lbl_total_rec)}: {len(df_src)}</span>'
        f'</div>'
        f'{body_items}'
        f'<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;padding:13px 16px;border-radius:12px;margin-top:12px;font-size:12px;flex-wrap:wrap;gap:8px;">'
        f'<span>{e(lbl_sum_billed)}: <strong>{e(format_sar(total_rev, lang))}</strong></span>'
        f'<span>{e(lbl_sum_coll)}: <strong style="color:#86efac;">{e(format_sar(paid_rev, lang))}</strong></span>'
        f'<span>{e(lbl_sum_parts)}: <strong style="color:#fca5a5;">{e(format_sar(total_parts, lang))}</strong></span>'
        f'<span>{e(lbl_sum_net)}: <strong style="color:#fde68a;">{e(format_sar(max(0.0, paid_rev - total_parts), lang))}</strong></span>'
        f'</div>'
        f'<div class="no-print" style="margin-top:14px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);color:#ffffff;border:none;padding:10px 26px;border-radius:10px;font-weight:700;cursor:pointer;font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">{e(lbl_print)}</button>'
        f'</div>'
        f'</div>'
    )
    dynamic_h = min(840, max(350, 245 + len(df_src) * 165))
    components.html(card_html, height=dynamic_h, scrolling=True)


DEVICE_BRANDS = {
    "ar": {
        "جوال ذكي": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "أخرى"
        ],
        "آيباد / جهاز لوحي": [
            "Apple", "Samsung", "Huawei",
            "Lenovo", "Xiaomi", "Microsoft", "أخرى"
        ],
        "لابتوب": [
            "Apple", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft", "Huawei", "Toshiba", "أخرى"
        ],
        "كمبيوتر مكتبي": [
            "Dell", "HP", "Lenovo", "Apple",
            "Asus", "Acer", "MSI", "Gigabyte", "تجميع خاص", "أخرى"
        ],
    },
    "en": {
        "Smartphone": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "Other"
        ],
        "iPad / Tablet": [
            "Apple", "Samsung", "Huawei",
            "Lenovo", "Xiaomi", "Microsoft", "Other"
        ],
        "Laptop": [
            "Apple", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft", "Huawei", "Toshiba", "Other"
        ],
        "Desktop PC": [
            "Dell", "HP", "Lenovo", "Apple",
            "Asus", "Acer", "MSI", "Gigabyte", "Custom PC", "Other"
        ],
    },
}


def load_demo_data():
    today_date = datetime.now().date()
    is_en = st.session_state.get("lang") == "en"
    if is_en:
        sample_tickets = [
            (
                "TK-40101", "Reema Al-Qahtani", "Salem Al-Dosari", "0501122334", "SN-IP-77412",
                "Smartphone", "Apple",
                "256 GB | iOS / iPadOS | 2 yrs",
                "Battery drains within two hours and shuts down unexpectedly at 25%.",
                "Replaced degraded battery with an OEM unit and calibrated charging cycle.",
                "Tested after repair; charging efficiency verified at 100%.",
                "", "Part Replacement / Repair", "Billing", "Paid", "Mada",
                str(today_date - timedelta(days=2)), "Fahad Al-Mutairi", "287.50 SAR",
                append_history(
                    append_history(
                        append_history("[]", "Reception", "Device checked in and tracking receipt issued."),
                        "Maintenance",
                        "Battery replaced, repair documented, and QA checklist passed."
                    ),
                    "Billing",
                    "Payment confirmed via Mada and final tax invoice issued."
                ),
                str(today_date - timedelta(days=1)), "0", "1",
                json.dumps(["Charging & Battery Test", "Camera & Audio Test", "Cellular & Wi-Fi Test"], ensure_ascii=False),
                "170", "80"
            ),
            (
                "TK-40102", "Omar Al-Zahrani", "Salem Al-Dosari", "0559988776", "SN-HP-61904",
                "Laptop", "HP",
                "8 GB | SATA SSD | 2 yrs",
                "Wi-Fi disconnects frequently and applications launch slowly.",
                "Not logged yet",
                "Inspecting wireless adapter and updating system drivers.",
                "", "OS & Software Fix", "Maintenance", "Unpaid", "Not specified yet",
                str(today_date - timedelta(days=1)), "Khaled Al-Shammari", "90 SAR",
                append_history(
                    append_history("[]", "Reception", "Device checked in and tracking receipt issued."),
                    "Maintenance",
                    "Device under technical diagnosis."
                ),
                str(today_date + timedelta(days=1)), "0", "1", "[]",
                "0", "90"
            ),
            (
                "TK-40103", "Lina Al-Shehri", "Salem Al-Dosari", "0544433221", "SN-LN-48290",
                "Desktop PC", "Lenovo",
                "8 GB | HDD | 8 yrs",
                "Clicking noise from inside chassis and fails to boot into OS.",
                "Not logged yet",
                "Mechanical hard drive has bad sectors; SSD upgrade recommended.",
                "", "Device Replacement Recommended", "Maintenance", "Unpaid", "Not specified yet",
                str(today_date - timedelta(days=3)), "Abdullah Al-Harbi", "350 SAR",
                append_history(
                    append_history("[]", "Reception", "Device checked in and tracking receipt issued."),
                    "Maintenance",
                    "Ticket routed to Maintenance for inspection."
                ),
                str(today_date - timedelta(days=1)), "0", "1", "[]",
                "250", "100"
            ),
        ]
    else:
        sample_tickets = [
            (
                "TK-40101", "ريما القحطاني", "سالم الدوسري", "0501122334", "SN-IP-77412",
                "جوال ذكي", "Apple",
                "256 جيجابايت | نظام آيفون | 2 سنوات",
                "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.",
                "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.",
                "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.",
                "", "إصلاح عطل / استبدال قطعة", "Billing", "Paid", "مدى",
                str(today_date - timedelta(days=2)), "فهد المطيري", "287.50 ر.س",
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
                "لابتوب", "HP",
                "8 جيجابايت | قرص تخزين سريع | 2 سنوات",
                "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.",
                "لم يُسجل بعد",
                "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.",
                "", "صيانة برمجية ونظام", "Maintenance", "Unpaid", "لم يُحدد بعد",
                str(today_date - timedelta(days=1)), "خالد الشمري", "90 ر.س",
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
                "كمبيوتر مكتبي", "Lenovo",
                "8 جيجابايت | قرص صلب تقليدي | 8 سنوات",
                "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.",
                "لم يُسجل بعد",
                "تم فحص القرص الميكانيكي ويوصى بالترقية إلى قرص تخزين سريع.",
                "", "توصية باستبدال الجهاز", "Maintenance", "Unpaid", "لم يُحدد بعد",
                str(today_date - timedelta(days=3)), "عبدالله الحربي", "350 ر.س",
                append_history(
                    append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
                    "الصيانة",
                    "تم تحويل التذكرة إلى قسم الصيانة للفحص."
                ),
                str(today_date - timedelta(days=1)), "0", "1", "[]",
                "250", "100"
            ),
        ]
    cur = conn.cursor()
    cur.executemany(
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
    invalidate_tickets_cache()


TEXTS = {
    "ar": {
        "dir": "rtl",
        "align": "right",
        "banner_badge": "نظام إدارة العمليات والفوترة الضريبية • الإصدار الذكي",
        "banner_title": "🏢 نظام إدارة مركز الصيانة والدعم الفني",
        "banner_sub": "إدارة متكاملة للتذاكر، فحص الجودة، والفواتير الضريبية الموحدة",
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
        "pay_methods": ["نقدي", "مدى", "بطاقة ائتمان / أبل باي", "تحويل بنكي"],
        "unassigned_method": "لم يُحدد بعد",
        "default_cust": "ريما القحطاني",
        "default_staff": "سالم الدوسري",
        "default_tech": "فهد المطيري",
        "other_tech_opt": "فني آخر (اكتب الاسم)",
        "ms_placeholder": "اختر خياراً أو أكثر...",
        "active_ticket_bar": (
            "<span class='strip-item'>التذكرة النشطة: <span class='pill-id'>{tid}</span></span>"
            "<span class='strip-item'>العميل: <strong>{cust}</strong></span>"
            "<span class='strip-item'>الجهاز: <strong>{dev}</strong></span>"
            "<span class='strip-item'>القسم: <strong>{stage}</strong></span>"
            "<span class='strip-item'>الدفع: <strong>{pay}</strong></span>"
        ),
        "rec_title": "🛎️ قسم الاستقبال — تسجيل العميل ومواصفات الجهاز وإيصال المتابعة",
        "rec_caption": "توثيق سريع لبيانات العميل ومواصفات الجهاز وموعد التسليم المتوقع مع كشف تلقائي للعملاء المتكررين.",
        "new_tid_msg": "**رقم التذكرة والفاتورة المخصص:** `{tid}`",
        "cust_name": "اسم العميل",
        "rec_staff": "اسم موظف الاستقبال",
        "mobile": "رقم الجوال",
        "sn": "الرقم التسلسلي",
        "missing_cust_err": "⚠️ يرجى إدخال اسم العميل قبل حفظ التذكرة.",
        "returning_cust_alert": "⭐ **عميل متكرر مسجل مسبقاً!** تم العثور على **{cnt}** زيارة/تذكرة سابقة (تطابق عبر: **{reasons}**).",
        "returning_hist_title": "📜 عرض سجل الزيارات السابقة للعميل ({cnt})",
        "dev_type": "نوع الجهاز",
        "brand": "الشركة المصنعة",
        "rec_specs_sec": "#### 📱 مواصفات الجهاز",
        "age_lbl": "عمر الجهاز (بالسنوات)",
        "ram_lbl": "الذاكرة العشوائية",
        "ram_opts": ["4 جيجابايت", "8 جيجابايت", "16 جيجابايت", "32 جيجابايت", "64 جيجابايت"],
        "stor_lbl": "نوع التخزين",
        "stor_opts_pc": ["قرص صلب تقليدي", "قرص تخزين سريع", "قرص تخزين فائق السرعة"],
        "cap_lbl_mob": "السعة التخزينية",
        "cap_opts_mob": ["64 جيجابايت", "128 جيجابايت", "256 جيجابايت", "512 جيجابايت", "1 تيرابايت"],
        "os_lbl_mob": "نظام التشغيل",
        "os_opts_mob": ["نظام آيفون", "نظام أندرويد", "نظام هواوي", "نظام ويندوز"],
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
        "rec_hist_fmt": "تم فتح التذكرة وإصدار إيصال متابعة -> {stage} (الفني: {tech})",
        "saved_rec_msg": "✅ تم حفظ التذكرة برقم `{tid}` وإصدار إيصال المتابعة.",
        "saved_rec_moved_msg": "✅ تم حفظ التذكرة `{tid}` ونقلها إلى **الصيانة** — اختر **«🔧 الصيانة»** من شريط الأقسام بالأعلى للمتابعة.",
        "show_track_card_btn": "🧾 عرض إيصال المتابعة",
        "hide_track_card_btn": "✖️ إخفاء إيصال المتابعة",
        "reg_tickets": "📋 التذاكر المسجلة وتتبع حالة الجهاز",
        "track_search": "بحث سريع برقم التذكرة أو اسم العميل أو الجوال:",
        "track_pick": "اختر تذكرة لعرض إيصال المتابعة ورسالة واتساب وسجل الحركات:",
        "timeline_title": "🕒 سجل تتبع حالة الجهاز",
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
        "no_maint_tickets": "📭 لا توجد تذاكر مخصصة لقسم الصيانة حالياً. انتقل إلى «🛎️ الاستقبال» لتسجيل تذكرة جديدة.",
        "pick_ticket_maint": "اختر الجهاز / التذكرة الموجودة في الصيانة:",
        "fixed_tid": "**رقم التذكرة الثابت:** `{tid}` | **القسم الحالي:** `{stage}` | **الفني المسؤول:** `{tech}`",
        "cust_info_line": "**العميل:** {cust} | **موظف الاستقبال:** {staff} | **رقم الجوال:** {phone}",
        "dev_info_line": "**معلومات الجهاز:** {dtype} — {brand} (`{sn}`)",
        "specs_info_line": "**مواصفات الجهاز:** {specs}",
        "cust_issue_box": "**📝 مشكلة الجهاز عند الاستقبال:** {issue}",
        "repaired_box": "**✍️ ما عمله الفني مسجلاً:** {rep}",
        "prev_notes": "**ملاحظات فنية سابقة:** {notes}",
        "repair_write_sec": "#### 1️⃣ توثيق ما عمله الفني وفحص الجودة",
        "repaired_lbl": "اكتب ما عمله الفني بالتفصيل (القطع المستبدلة / الإصلاح):",
        "repaired_ph": "مثال: تم استبدال الشاشة وتنظيف المروحة وتغيير المعجون الحراري واختبار التشغيل...",
        "repaired_empty_msg": "لم يُسجل عمل الفني بعد",
        "qa_lbl": "قائمة فحص الجودة قبل التسليم:",
        "qa_prefix": "فحص الجودة",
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
        "maint_hist_fmt": "الفني ({tech}): {rep} | التكلفة: {cost} -> {stage}",
        "saved_diag_msg": "✅ تم حفظ عمل الفني للتذكرة `{tid}`.",
        "saved_diag_moved_msg": "✅ تم حفظ عمل الفني للتذكرة `{tid}` ونقلها إلى **الحساب** — اختر **«💳 الحساب»** من شريط الأقسام بالأعلى.",
        "bill_title": "💳 قسم الحساب — الفوترة الضريبية (15%) وتأكيد الدفع",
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
        "bill_mgmt": "#### 🧾 اعتماد الدفع وحساب الضريبة (15%)",
        "pick_ticket_bill": "اختر الفاتورة المخصصة للحساب:",
        "parts_bill_lbl": "قطع الغيار (ر.س)",
        "labor_bill_lbl": "أجور الصيانة (ر.س)",
        "discount_lbl": "الخصم (ر.س)",
        "vat_chk_lbl": "تطبيق ضريبة القيمة المضافة (15%)",
        "bill_summary_line": "**قطع الغيار:** `{parts}` &nbsp;|&nbsp; **أجور الصيانة:** `{labor}` &nbsp;|&nbsp; **الخصم:** `{disc}` &nbsp;|&nbsp; **ضريبة 15%:** `{vat}` &nbsp;|&nbsp; **الإجمالي النهائي:** `{total}`",
        "pay_status": "حالة الدفع",
        "pay_opts": ["غير مدفوع", "مدفوع"],
        "pay_method_lbl": "طريقة الدفع",
        "move_stage": "إبقاء الفاتورة في الحساب أو إعادتها للصيانة:",
        "bill_stage_choices": ["الحساب", "الصيانة"],
        "save_bill_btn": "💾 حفظ الفاتورة وحالة الدفع",
        "bill_hist_fmt": "حالة الدفع: {pay} ({meth}) — الإجمالي شامل الضريبة: {total}",
        "bill_saved_msg": "✅ تم حفظ الفاتورة `{tid}` ({pay}).",
        "print_btn": "🖨️ معاينة وطباعة الفاتورة الضريبية",
        "hide_print_btn": "✖️ إخفاء الفاتورة",
        "mgr_title": "🔐 قسم المدير — التحليلات المالية والأرباح والإدارة الكاملة",
        "mgr_warn": "هذا القسم مخصص للمدير ولا يُفتح إلا برقم الدخول الخاص. يمكن لمسؤول التوظيف الاطلاع على الرقم في «نبذة عن الموقع».",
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
        "mgr_export_csv": "📥 تصدير قاعدة البيانات (جدول)",
        "mgr_add_sec": "#### ➕ إضافة تذكرة جديدة وتوجيهها لأي قسم مباشرة",
        "mgr_target_stage": "القسم المبدئي للتذكرة",
        "mgr_decision_lbl": "القرار / التشخيص",
        "mgr_cost_lbl": "المبلغ / التكلفة (ر.س)",
        "mgr_new_cust_def": "عميل جديد",
        "mgr_new_issue_def": "وصف المشكلة من العميل",
        "mgr_new_dec_def": "إصلاح عطل / استبدال قطعة",
        "mgr_new_note_def": "تم الإنشاء من لوحة المدير.",
        "mgr_create_btn": "➕ إنشاء التذكرة في النظام",
        "mgr_new_hist_fmt": "إنشاء تذكرة من لوحة المدير في قسم {stage}",
        "mgr_created_msg": "✅ تم إنشاء التذكرة `{tid}` في قسم `{stage}`.",
        "mgr_edit_sec": "#### 🛠️ تعديل وتحكم كامل بأي تذكرة عبر الأقسام",
        "mgr_pick_edit": "اختر العميل / التذكرة المراد إدارتها أو تعديلها:",
        "mgr_stage_lbl": "تحويل التذكرة إلى القسم",
        "mgr_specs_lbl": "مواصفات الجهاز",
        "mgr_rep_lbl": "ما عمله الفني (كتابة)",
        "mgr_notes_lbl": "الملاحظات والتقرير الفني",
        "mgr_save_edit_btn": "💾 حفظ جميع التعديلات على التذكرة",
        "mgr_edit_hist_fmt": "تعديل إداري -> القسم: {stage} | الفني: {tech} | الدفع: {pay}",
        "mgr_saved_edit_msg": "✅ تم حفظ جميع تعديلات التذكرة `{tid}` وتحديث قسمها إلى `{stage}`.",
        "mgr_preview_type": "نوع المستند للمعاينة / الطباعة للإدارة:",
        "mgr_preview_opts": ["فاتورة صيانة ودفع ضريبية", "إيصال استلام ومتابعة"],
        "mgr_show_card_btn": "🧾 عرض مستند التذكرة",
        "mgr_hide_card_btn": "✖️ إخفاء مستند التذكرة",
        "search_lbl": "🔎 بحث برقم التذكرة أو اسم العميل أو موظف الاستقبال أو رقم الجوال أو الرقم التسلسلي",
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
            "مع فحص الجودة، تنبيهات مواعيد التسليم، والفوترة الضريبية."
        ),
        "mgr_creds_title": "#### 🔑 بيانات دخول قسم المدير (لمسؤولي التوظيف والمستعرضين)",
        "mgr_pin_line": "**رقم الدخول الخاص بالمدير:** `{pin}`",
        "mgr_pin_hint": "انتقل إلى قسم «المدير» وأدخل الرقم أعلاه لتجربة التحليلات المالية، حساب صافي الأرباح، تصدير البيانات، والتقرير الموحد.",
        "feats_title": "#### ✨ أبرز الإضافات والمزايا التشغيلية:",
        "feats": [
            "- **تفصيل قطع الغيار وأجور اليد:** فصل تكلفة القطع عن أجور الصيانة لحساب صافي الأرباح بدقة في لوحة المدير.",
            "- **مراقبة مواعيد التسليم:** تنبيهات تلقائية للتذاكر المتأخرة أو المستحقة اليوم.",
            "- **إشعارات واتساب الجاهزة:** إرسال تفاصيل الاستلام أو الفاتورة الضريبية للعميل بضغطة زر.",
            "- **سجل العميل المتكرر وفحص الجودة:** كشف الزيارات السابقة وتوثيق اختبارات الجهاز قبل التسليم.",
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
        "unassigned_method": "Not specified yet",
        "default_cust": "Reema Al-Qahtani",
        "default_staff": "Salem Al-Dosari",
        "default_tech": "Fahad Al-Mutairi",
        "other_tech_opt": "Other Technician (Type Name)",
        "ms_placeholder": "Choose one or more options...",
        "active_ticket_bar": (
            "<span class='strip-item'>Active Ticket: <span class='pill-id'>{tid}</span></span>"
            "<span class='strip-item'>Customer: <strong>{cust}</strong></span>"
            "<span class='strip-item'>Device: <strong>{dev}</strong></span>"
            "<span class='strip-item'>Stage: <strong>{stage}</strong></span>"
            "<span class='strip-item'>Payment: <strong>{pay}</strong></span>"
        ),
        "rec_title": "🛎️ Reception — Intake, Specs & Tracking Receipt",
        "rec_caption": "Fast intake with device specs, expected delivery tracking, and returning customer detection.",
        "new_tid_msg": "**Ticket & Invoice ID:** `{tid}`",
        "cust_name": "Customer Name",
        "rec_staff": "Receptionist Name",
        "mobile": "Mobile Number",
        "sn": "Serial Number / IMEI",
        "missing_cust_err": "⚠️ Please enter the customer's name before saving the ticket.",
        "returning_cust_alert": "⭐ **Returning Customer/Device Detected!** Found **{cnt}** previous visit(s) (matched by: **{reasons}**).",
        "returning_hist_title": "📜 View Previous Customer Visits ({cnt})",
        "dev_type": "Device Type",
        "brand": "Manufacturer / Brand",
        "rec_specs_sec": "#### 📱 Device Specs",
        "age_lbl": "Device Age (Years)",
        "ram_lbl": "RAM",
        "ram_opts": ["4 GB", "8 GB", "16 GB", "32 GB", "64 GB"],
        "stor_lbl": "Storage",
        "stor_opts_pc": ["HDD", "SATA SSD", "NVMe M.2 SSD"],
        "cap_lbl_mob": "Storage Capacity",
        "cap_opts_mob": ["64 GB", "128 GB", "256 GB", "512 GB", "1 TB"],
        "os_lbl_mob": "Operating System",
        "os_opts_mob": ["iOS / iPadOS", "Android", "HarmonyOS", "Windows"],
        "rec_date": "Reception Date",
        "exp_delivery_lbl": "Expected Delivery Date",
        "quick_issues_lbl": "Quick Common Fault Tags (auto-