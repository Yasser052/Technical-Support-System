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
‎        "نظام إدارة مركز الصيانة والدعم الفني"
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
‎        "فهد المطيري",
‎        "خالد الشمري",
‎        "عبدالله الحربي",
‎        "مشاري العتيبي",
‎        "فني آخر (اكتب الاسم)",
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
‎    "جوال ذكي": "Smartphone",
‎    "جوال (Smartphone)": "Smartphone",
‎    "آيباد / جهاز لوحي": "iPad / Tablet",
‎    "آيباد / جهاز لوحي (iPad / Tablet)": "iPad / Tablet",
‎    "لابتوب": "Laptop",
‎    "لابتوب (Laptop)": "Laptop",
‎    "كمبيوتر مكتبي": "Desktop PC",
‎    "كمبيوتر مكتبي (Desktop PC)": "Desktop PC",
‎    "تجميع خاص": "Custom PC",
‎    "تجميع خاص (Custom PC)": "Custom PC",
‎    "أخرى": "Other",
‎    "قرص صلب تقليدي": "HDD",
    "HDD تقليدي": "HDD",
‎    "قرص تخزين سريع": "SATA SSD",
‎    "قرص تخزين فائق السرعة": "NVMe M.2 SSD",
‎    "نظام آيفون": "iOS / iPadOS",
‎    "نظام أندرويد": "Android",
‎    "نظام هواوي": "HarmonyOS",
‎    "نظام ويندوز": "Windows",
‎    "نقدي": "Cash",
‎    "نقدي (Cash)": "Cash",
‎    "مدى": "Mada",
‎    "مدى (Mada)": "Mada",
‎    "بطاقة ائتمان / أبل باي": "Credit Card / Apple Pay",
‎    "بطاقة ائتمان / Apple Pay": "Credit Card / Apple Pay",
‎    "تحويل بنكي": "Bank Transfer",
‎    "لم يُحدد بعد": "Not specified yet",
‎    "لم يُسجل عمل الفني بعد": "No technician work logged yet",
‎    "لم يُسجل بعد": "Not logged yet",
‎    "قيد الانتظار": "Pending",
‎    "إصلاح عطل / استبدال قطعة": "Part Replacement / Repair",
‎    "صيانة برمجية ونظام": "OS & Software Fix",
‎    "صيانة وقائية وتنظيف": "Preventive Maintenance & Cleaning",
‎    "توصية باستبدال الجهاز": "Device Replacement Recommended",
‎    "فهد المطيري": "Fahad Al-Mutairi",
‎    "خالد الشمري": "Khaled Al-Shammari",
‎    "عبدالله الحربي": "Abdullah Al-Harbi",
‎    "مشاري العتيبي": "Mishari Al-Otaibi",
‎    "سالم الدوسري": "Salem Al-Dosari",
‎    "ريما القحطاني": "Reema Al-Qahtani",
‎    "عمر الزهراني": "Omar Al-Zahrani",
‎    "لينا الشهري": "Lina Al-Shehri",
‎    "عميل جديد": "New Customer",
‎    "فحص الشحن والبطارية": "Charging & Battery Test",
‎    "اختبار الشاشة واللمس": "Display & Touch Test",
‎    "اختبار الكاميرا والصوت": "Camera & Audio Test",
‎    "اختبار الشبكة والواي فاي": "Cellular & Wi-Fi Test",
‎    "تنظيف الجهاز وإزالة البصمات": "Device Cleaning & Sanitization",
‎    "كسر في الشاشة / اللمس": "Cracked Screen / Touch Issue",
‎    "ضعف أو تلف البطارية": "Weak / Faulty Battery",
‎    "عطل في منفذ الشحن": "Charging Port Issue",
‎    "بطء النظام / فورمات وبرمجة": "OS Slow / Software Format",
‎    "ارتفاع الحرارة وتنظيف داخلي": "Overheating & Internal Cleaning",
‎    "الجهاز لا يعمل نهائياً": "Device Not Powering On",
‎    "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني.": (
        "Registered at reception pending technical inspection."
    ),
‎    "وصف المشكلة من العميل": "Reported device issue",
‎    "تم الإنشاء من لوحة المدير.": "Created from Manager dashboard.",
‎    "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.": (
        "Battery drains within two hours and shuts down unexpectedly at 25%."
    ),
‎    "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.": (
        "Replaced degraded battery with an OEM unit and calibrated charging cycle."
    ),
‎    "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.": (
        "Tested after repair; charging efficiency verified at 100%."
    ),
‎    "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.": (
        "Wi-Fi disconnects frequently and applications launch slowly."
    ),
‎    "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.": (
        "Inspecting wireless adapter and updating system drivers."
    ),
‎    "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.": (
        "Clicking noise from inside chassis and fails to boot into OS."
    ),
‎    "تم فحص القرص الميكانيكي (Bad Sectors) ويوصى بالترقية إلى SSD.": (
        "Mechanical hard drive has bad sectors; SSD upgrade recommended."
    ),
‎    "الاستقبال": "Reception",
‎    "الصيانة": "Maintenance",
‎    "الحساب": "Billing",
‎    "المدير": "Manager",
‎    "غير مدفوع": "Unpaid",
‎    "مدفوع": "Paid",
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
    "Registered at reception pending technical inspection.": (
‎        "تم تسجيل الجهاز في الاستقبال بانتظار الفحص الفني."
    ),
    "Reported device issue": "وصف المشكلة من العميل",
    "Created from Manager dashboard.": "تم الإنشاء من لوحة المدير.",
    "Battery drains within two hours and shuts down unexpectedly at 25%.": (
‎        "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%."
    ),
    "Replaced degraded battery with an OEM unit and calibrated charging cycle.": (
‎        "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل."
    ),
    "Tested after repair; charging efficiency verified at 100%.": (
‎        "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%."
    ),
    "Wi-Fi disconnects frequently and applications launch slowly.": (
‎        "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج."
    ),
    "Inspecting wireless adapter and updating system drivers.": (
‎        "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام."
    ),
    "Clicking noise from inside chassis and fails to boot into OS.": (
‎        "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام."
    ),
    "Mechanical hard drive has bad sectors; SSD upgrade recommended.": (
‎        "تم فحص القرص الميكانيكي ويوصى بالترقية إلى قرص تخزين سريع."
    ),
    "Reception": "الاستقبال",
    "Maintenance": "الصيانة",
    "Billing": "الحساب",
    "Manager": "المدير",
    "Unpaid": "غير مدفوع",
    "Paid": "مدفوع",
}

PHRASE_PAIRS_AR_EN = [
‎    ("تم استبدال", "Replaced"),
‎    ("تم تغيير", "Replaced"),
‎    ("تم إصلاح", "Repaired"),
‎    ("تم تنظيف", "Cleaned"),
‎    ("تم تحديث", "Updated"),
‎    ("تم فحص", "Tested"),
‎    ("تم اختبار", "Tested"),
‎    ("تغيير المعجون الحراري", "replaced thermal paste"),
‎    ("المعجون الحراري", "thermal paste"),
‎    ("منفذ الشحن", "charging port"),
‎    ("قاعدة الشحن", "charging port"),
‎    ("اللوحة الأم", "motherboard"),
‎    ("لوحة المفاتيح", "keyboard"),
‎    ("الشاشة واللمس", "screen and touch"),
‎    ("الشاشة", "screen"),
‎    ("شاشة", "screen"),
‎    ("البطارية", "battery"),
‎    ("بطارية", "battery"),
‎    ("المروحة", "cooling fan"),
‎    ("مروحة", "cooling fan"),
‎    ("السماعة", "speaker"),
‎    ("الكاميرا", "camera"),
‎    ("الواي فاي", "Wi-Fi"),
‎    ("الشبكة", "network"),
‎    ("النظام", "system"),
‎    ("فورمات", "OS format"),
‎    ("برمجة", "software setup"),
‎    ("كسر في", "cracked"),
‎    ("عطل في", "fault in"),
‎    ("مشكلة في", "issue with"),
‎    ("لا يعمل", "not working"),
‎    ("لا يشحن", "not charging"),
‎    ("ارتفاع الحرارة", "overheating"),
‎    ("الجهاز", "device"),
‎    ("أحمد", "Ahmed"),
‎    ("محمد", "Mohammed"),
‎    ("سارة", "Sara"),
‎    ("نورة", "Noura"),
‎    ("علي", "Ali"),
‎    ("ياسر", "Yasser"),
‎    ("خالد", "Khaled"),
‎    ("فهد", "Fahad"),
‎    ("عبدالله", "Abdullah"),
‎    ("ريما", "Reema"),
‎    ("عمر", "Omar"),
‎    ("لينا", "Lina"),
‎    ("سالم", "Salem"),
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
        body = body.replace(
‎            "تم تسجيل الجهاز وإصدار إيصال متابعة.",
            "Device checked in and tracking receipt issued.",
        )
        body = body.replace(
‎            "تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة.",
            "Battery replaced, repair documented, and QA checklist passed.",
        )
        body = body.replace(
‎            "تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية.",
            "Payment confirmed via Mada and final tax invoice issued.",
        )
        body = body.replace("الجهاز قيد الفحص الفني.", "Device under technical diagnosis.")
        body = body.replace(
‎            "تم تحويل التذكرة إلى قسم الصيانة للفحص.",
            "Ticket routed to Maintenance for inspection.",
        )
        body = body.replace(
‎            "تم فتح التذكرة وإصدار إيصال متابعة ->",
            "Ticket opened & tracking receipt issued ->",
        )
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
        body = body.replace(
            "Device checked in and tracking receipt issued.",
‎            "تم تسجيل الجهاز وإصدار إيصال متابعة.",
        )
        body = body.replace(
            "Battery replaced, repair documented, and QA checklist passed.",
‎            "تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة.",
        )
        body = body.replace(
            "Payment confirmed via Mada and final tax invoice issued.",
‎            "تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية.",
        )
        body = body.replace("Device under technical diagnosis.", "الجهاز قيد الفحص الفني.")
        body = body.replace(
            "Ticket routed to Maintenance for inspection.",
‎            "تم تحويل التذكرة إلى قسم الصيانة للفحص.",
        )
        body = body.replace(
            "Ticket opened & tracking receipt issued ->",
‎            "تم فتح التذكرة وإصدار إيصال متابعة ->",
        )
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
            f'<a href="{html.escape(wa_url)}" target="_blank" style="display:block;'
            f'text-align:center;background:#25D366;color:#ffffff;padding:10px 16px;'
            f'border-radius:10px;font-weight:700;text-decoration:none;">'
            f'{html.escape(label_txt)}</a>',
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
        f'font-size:12.5px;text-align:{align};border-bottom:2px solid #c7d2fe;'
        f'white-space:nowrap;">{e(str(c))}</th>'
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
                    f'padding:2px 9px;border-radius:999px;font-weight:700;font-size:12px;'
                    f'white-space:nowrap;">{e(val_s)}</span>'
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
                    f'padding:2px 10px;border-radius:999px;font-weight:700;font-size:11.5px;'
                    f'white-space:nowrap;">{e(val_s)}</span>'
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
        f'border-radius:12px;background:#ffffff;box-shadow:0 2px 8px rgba(15,23,42,0.04);'
        f'margin-bottom:10px;">'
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
            f'<div style="display:flex;justify-content:space-between;align-items:center;'
            f'font-size:12.5px;margin-bottom:4px;">'
            f'<span style="font-weight:700;color:#1e1b4b;">{e(str(label))}</span>'
            f'<span style="font-weight:700;color:{bar_color};background:#f8fafc;'
            f'border:1px solid #e2e8f0;padding:1px 8px;border-radius:999px;font-size:11.5px;">'
            f'{cnt} ({pct_share}%)</span>'
            f'</div>'
            f'<div style="width:100%;height:10px;background:#e2e8f0;border-radius:999px;overflow:hidden;">'
            f'<div style="width:{pct_bar}%;height:100%;background:{bar_color};border-radius:999px;"></div>'
            f'</div>'
            f'</div>'
        )

    card = (
        f'<div dir="{direction}" style="direction:{direction};text-align:{align};background:#ffffff;'
        f'border:1px solid #e2e8f0;border-radius:14px;padding:14px 16px;'
        f'box-shadow:0 3px 10px rgba(15,23,42,0.04);margin-bottom:10px;">'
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
    dev_t = tr_val(row_dict.get("device_type", "-"), lang)
    dev_b = tr_val(row_dict.get("brand", "-"), lang)
    dev_val = f"{dev_t} - {dev_b}"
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
            else f"Department: <strong>{e(str(stage_label))}</strong> &nbsp;|&nbsp; Warranty: <strong>30 Days</strong>"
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
            f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-inline-start:4px solid #10b981;'
            f'padding:10px 12px;border-radius:10px;font-size:13px;color:#064e3b;">'
            f'{e(rep_val)}</div>'
            f'</div>'
        )
        p_disp = format_sar(p_num, lang)
        l_disp = format_sar(l_num, lang)
        d_disp = format_sar(d_calc, lang)
        tax_breakdown_html = (
            f'<div style="display:flex;justify-content:space-between;background:#f8fafc;'
            f'border:1px solid #e2e8f0;border-radius:10px;padding:8px 12px;margin-bottom:10px;'
            f'font-size:11.5px;color:#334155;flex-wrap:wrap;gap:6px;">'
            f'<span>{e(lbl_parts)}: <strong>{e(p_disp)}</strong></span>'
            f'<span>{e(lbl_labor)}: <strong>{e(l_disp)}</strong></span>'
            f'<span>{e(lbl_disc)}: <strong>{e(d_disp)}</strong></span>'
            f'<span>{e(lbl_vat)}: <strong>{e(v_disp)}</strong></span>'
            f'</div>'
        )

        footer_html = (
            f'{tax_breakdown_html}'
            f'<div style="display:flex;justify-content:space-between;align-items:center;'
            f'background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;'
            f'padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{e(lbl_method)}: <strong style="color:#e0e7ff;">{e(meth_val)}</strong></div>'
            f'<div style="color:#c7d2fe;">{lbl_dept_warranty}</div>'
            f'</div>'
            f'<div style="text-align:end;background:rgba(255,255,255,0.12);padding:7px 14px;'
            f'border-radius:10px;border:1px solid rgba(255,255,255,0.2);">'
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
            f'<div style="display:flex;justify-content:space-between;align-items:center;'
            f'background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;'
            f'padding:14px 16px;border-radius:12px;gap:10px;flex-wrap:wrap;">'
            f'<div style="font-size:12px;line-height:1.65;">'
            f'<div>{e(lbl_exp_del)}: <strong style="color:#a5f3fc;">{e(delivery_txt)}</strong></div>'
            f'<div style="color:#c7d2fe;">{e(lbl_track_stg)}: <strong>{e(str(stage_label))}</strong></div>'
            f'</div>'
            f'<div style="text-align:end;font-size:11.5px;color:#e0e7ff;'
            f'background:rgba(255,255,255,0.1);padding:6px 12px;border-radius:8px;">'
            f'{e(lbl_ver_code)}: <strong>{e(str(row_dict.get("ticket_id", "-")))}-{ver_suffix}</strong>'
            f'</div>'
            f'</div>'
        )
        card_height = 500

    tid_val = str(row_dict.get("ticket_id", "-"))
    tdate_val = str(row_dict.get("ticket_date", "-"))
    phone_val = str(row_dict.get("customer_phone", "-"))
    sn_val = str(row_dict.get("device_sn", "-"))

    card_html = (
        f'<style>'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:transparent; color:#0f172a;'
        f'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Tahoma,Arial,sans-serif;'
        f'background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;'
        f'padding:18px 20px;color:#0f172a;box-shadow:0 8px 24px rgba(30,27,75,0.08);">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;'
        f'border-bottom:1.5px dashed #cbd5e1;padding-bottom:11px;margin-bottom:12px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:17.5px;font-weight:800;color:#1e1b4b;">{e(doc_title)}</div>'
        f'<div style="font-size:12px;color:#475569;margin-top:2px;">{e(lbl_ticket_id)}: '
        f'<strong style="color:#4f46e5;">{e(tid_val)}</strong> &nbsp;|&nbsp; '
        f'{e(lbl_date)}: <strong>{e(tdate_val)}</strong></div>'
        f'</div>'
        f'<span style="background:{badge_bg};color:{badge_fg};border:1px solid {badge_border};'
        f'padding:5px 14px;border-radius:999px;font-weight:700;font-size:12px;">{e(badge_text)}</span>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(2,minmax(130px,1fr));gap:8px;'
        f'background:#f8fafc;border:1px solid #e2e8f0;padding:11px;border-radius:12px;margin-bottom:12px;font-size:12px;">'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
        f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_customer)}</span>'
        f'<strong style="color:#1e1b4b;">{e(cust_val)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
        f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_mobile)}</span>'
        f'<strong style="color:#1e1b4b;">{e(phone_val)}</strong></div>'
        f'{third_cell}'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
        f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_device)}</span>'
        f'<strong style="color:#1e1b4b;">{e(dev_val)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
        f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_sn)}</span>'
        f'<strong style="color:#4338ca;">{e(sn_val)}</strong></div>'
        f'<div style="background:#ffffff;padding:7px 10px;border-radius:8px;border:1px solid #e2e8f0;">'
        f'<span style="color:#64748b;display:block;font-size:10.5px;">{e(lbl_specs)}</span>'
        f'<strong style="color:#1e1b4b;">{e(specs_val)}</strong></div>'
        f'</div>'
        f'<div style="margin-bottom:10px;">'
        f'<div style="font-weight:700;color:#b45309;font-size:12.5px;margin-bottom:4px;">{e(lbl_issue)}</div>'
        f'<div style="background:#fffbeb;border:1px solid #fde68a;border-inline-start:4px solid #f59e0b;'
        f'padding:9px 12px;border-radius:10px;font-size:12.5px;color:#78350f;">{e(issue_val)}</div>'
        f'</div>'
        f'{work_section}'
        f'{footer_html}'
        f'<div class="no-print" style="margin-top:12px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);'
        f'color:#ffffff;border:none;padding:9px 26px;border-radius:10px;font-weight:700;cursor:pointer;'
        f'font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">{e(lbl_print)}</button>'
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
            f'{e(lbl_empty)}</div>'
        )
    else:
        blocks = []
        for idx, (_, r) in enumerate(df_src.iterrows(), start=1):
            c_name = e(tr_val(r.get("customer_name", "-"), lang))
            t_id = e(str(r.get("ticket_id", "-")))
            stg_d = e(str(r.get("stage_disp", "-")))
            ph_v = e(str(r.get("customer_phone", "-")))
            stf_v = e(tr_val(r.get("reception_staff", "-"), lang))
            tch_v = e(tr_val(r.get("technician_name", "-"), lang))
            dev_v = e(f"{tr_val(r.get('device_type', '-'), lang)} - {tr_val(r.get('brand', '-'), lang)}")
            sn_v = e(str(r.get("device_sn", "-")))
            spc_v = e(tr_val(r.get("device_specs", "-"), lang))
            iss_v = e(tr_val(r.get("customer_issue", "-"), lang))
            rep_v = e(tr_val(r.get("repaired_text", "-"), lang))
            pay_d = e(str(r.get("pay_disp", "-")))
            mth_v = e(tr_val(r.get("payment_method", "-"), lang))
            prt_v = e(format_sar(parse_sar_amount(r.get("parts_cost")), lang))
            tot_v = e(format_currency_str(r.get("cost_est", "-"), lang))

            blocks.append(
                f'<div style="border:1px solid #e2e8f0;border-inline-start:4px solid #4f46e5;'
                f'background:#f8fafc;border-radius:12px;padding:12px 14px;margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;'
                f'gap:8px;flex-wrap:wrap;margin-bottom:7px;border-bottom:1px solid #e2e8f0;padding-bottom:6px;">'
                f'<span style="font-weight:800;color:#1e1b4b;font-size:13.5px;">{idx}. {e(lbl_cust)}: {c_name} '
                f'&nbsp;|&nbsp; <span style="color:#4f46e5;">{t_id}</span></span>'
                f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;'
                f'padding:2px 11px;border-radius:999px;font-size:11.5px;font-weight:700;">{stg_d}</span>'
                f'</div>'
                f'<div style="font-size:12px;color:#1e293b;line-height:1.75;">'
                f'<strong>{e(lbl_phone)}:</strong> {ph_v} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_staff)}:</strong> {stf_v} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_tech)}:</strong> {tch_v}<br>'
                f'<strong>{e(lbl_dev)}:</strong> {dev_v} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_sn)}:</strong> {sn_v} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_specs)}:</strong> {spc_v}<br>'
                f'<strong>{e(lbl_issue)}:</strong> {iss_v}<br>'
                f'<strong>{e(lbl_work)}:</strong> {rep_v}<br>'
                f'<strong>{e(lbl_pay)}:</strong> <span style="color:#065f46;font-weight:700;">{pay_d}</span> ({mth_v}) '
                f'&nbsp;|&nbsp; <strong>{e(lbl_parts)}:</strong> {prt_v} &nbsp;|&nbsp; '
                f'<strong>{e(lbl_total)}:</strong> <span style="color:#4338ca;font-weight:800;">{tot_v}</span>'
                f'</div>'
                f'</div>'
            )
        body_items = "".join(blocks)

    net_collected = format_sar(max(0.0, paid_rev - total_parts), lang)
    card_html = (
        f'<style>'
        f':root {{ color-scheme: light; }}'
        f'body {{ margin:0; background:transparent; color:#0f172a;'
        f'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif; }}'
        f'@media print {{ .no-print {{ display:none !important; }} }}'
        f'</style>'
        f'<div dir="{direction}" style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Tahoma,Arial,sans-serif;'
        f'background:#ffffff;border:1.5px solid #c7d2fe;border-top:5px solid #4f46e5;border-radius:16px;'
        f'padding:20px;color:#0f172a;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;'
        f'border-bottom:1.5px dashed #cbd5e1;padding-bottom:12px;margin-bottom:14px;gap:8px;flex-wrap:wrap;">'
        f'<div>'
        f'<div style="font-size:18px;font-weight:800;color:#1e1b4b;">{e(lbl_report_title)}</div>'
        f'<div style="font-size:12.5px;color:#475569;margin-top:2px;">{e(lbl_date)}: <strong>{e(today_str)}</strong></div>'
        f'</div>'
        f'<span style="background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;'
        f'padding:5px 14px;border-radius:999px;font-weight:700;font-size:12.5px;">'
        f'{e(lbl_total_rec)}: {len(df_src)}</span>'
        f'</div>'
        f'{body_items}'
        f'<div style="display:flex;justify-content:space-between;align-items:center;'
        f'background:linear-gradient(135deg,#1e1b4b 0%,#312e81 100%);color:#ffffff;'
        f'padding:13px 16px;border-radius:12px;margin-top:12px;font-size:12px;flex-wrap:wrap;gap:8px;">'
        f'<span>{e(lbl_sum_billed)}: <strong>{e(format_sar(total_rev, lang))}</strong></span>'
        f'<span>{e(lbl_sum_coll)}: <strong style="color:#86efac;">{e(format_sar(paid_rev, lang))}</strong></span>'
        f'<span>{e(lbl_sum_parts)}: <strong style="color:#fca5a5;">{e(format_sar(total_parts, lang))}</strong></span>'
        f'<span>{e(lbl_sum_net)}: <strong style="color:#fde68a;">{e(net_collected)}</strong></span>'
        f'</div>'
        f'<div class="no-print" style="margin-top:14px;text-align:center;">'
        f'<button onclick="window.print()" style="background:linear-gradient(135deg,#4f46e5 0%,#3730a3 100%);'
        f'color:#ffffff;border:none;padding:10px 26px;border-radius:10px;font-weight:700;cursor:pointer;'
        f'font-size:13.5px;box-shadow:0 4px 12px rgba(79,70,229,0.28);">{e(lbl_print)}</button>'
        f'</div>'
        f'</div>'
    )
    dynamic_h = min(840, max(350, 245 + len(df_src) * 165))
    components.html(card_html, height=dynamic_h, scrolling=True)


DEVICE_BRANDS = {
    "ar": {
‎        "جوال ذكي": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "أخرى",
        ],
‎        "آيباد / جهاز لوحي": [
            "Apple", "Samsung", "Huawei",
            "Lenovo", "Xiaomi", "Microsoft", "أخرى",
        ],
‎        "لابتوب": [
            "Apple", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft", "Huawei", "Toshiba", "أخرى",
        ],
‎        "كمبيوتر مكتبي": [
            "Dell", "HP", "Lenovo", "Apple",
            "Asus", "Acer", "MSI", "Gigabyte", "تجميع خاص", "أخرى",
        ],
    },
    "en": {
        "Smartphone": [
            "Apple", "Samsung", "Huawei", "Xiaomi", "Honor",
            "Oppo", "Realme", "Google Pixel", "OnePlus", "Vivo", "Nokia", "Other",
        ],
        "iPad / Tablet": [
            "Apple", "Samsung", "Huawei",
            "Lenovo", "Xiaomi", "Microsoft", "Other",
        ],
        "Laptop": [
            "Apple", "Dell", "HP", "Lenovo", "Asus",
            "Acer", "MSI", "Microsoft", "Huawei", "Toshiba", "Other",
        ],
        "Desktop PC": [
            "Dell", "HP", "Lenovo", "Apple",
            "Asus", "Acer", "MSI", "Gigabyte", "Custom PC", "Other",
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
                        "Battery replaced, repair documented, and QA checklist passed.",
                    ),
                    "Billing",
                    "Payment confirmed via Mada and final tax invoice issued.",
                ),
                str(today_date - timedelta(days=1)), "0", "1",
                json.dumps(["Charging & Battery Test", "Camera & Audio Test", "Cellular & Wi-Fi Test"], ensure_ascii=False),
                "170", "80",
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
                    "Device under technical diagnosis.",
                ),
                str(today_date + timedelta(days=1)), "0", "1", "[]",
                "0", "90",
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
                    "Ticket routed to Maintenance for inspection.",
                ),
                str(today_date - timedelta(days=1)), "0", "1", "[]",
                "250", "100",
            ),
        ]
    else:
        sample_tickets = [
            (
                "TK-40101", "ريما القحطاني", "سالم الدوسري", "0501122334", "SN-IP-77412",
‎                "جوال ذكي", "Apple",
‎                "256 جيجابايت | نظام آيفون | 2 سنوات",
‎                "البطارية تفرغ بسرعة خلال ساعتين وتنطفئ فجأة عند 25%.",
‎                "تم استبدال البطارية التالفة ببطارية أصلية وفحص دورة الشحن بالكامل.",
‎                "تم اختبار الجهاز بعد الإصلاح وثبتت كفاءة الشحن بنسبة 100%.",
‎                "", "إصلاح عطل / استبدال قطعة", "Billing", "Paid", "مدى",
                str(today_date - timedelta(days=2)), "فهد المطيري", "287.50 ر.س",
                append_history(
                    append_history(
                        append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
‎                        "الصيانة",
‎                        "تم استبدال البطارية وتوثيق العمل الفني واجتياز فحص الجودة.",
                    ),
‎                    "الحساب",
‎                    "تم تأكيد الدفع عبر مدى وإصدار الفاتورة الضريبية النهائية.",
                ),
                str(today_date - timedelta(days=1)), "0", "1",
                json.dumps(["فحص الشحن والبطارية", "اختبار الكاميرا والصوت", "اختبار الشبكة والواي فاي"], ensure_ascii=False),
                "170", "80",
            ),
            (
                "TK-40102", "عمر الزهراني", "سالم الدوسري", "0559988776", "SN-HP-61904",
‎                "لابتوب", "HP",
‎                "8 جيجابايت | قرص تخزين سريع | 2 سنوات",
‎                "الجهاز يفصل الواي فاي باستمرار ويوجد بطء في فتح البرامج.",
‎                "لم يُسجل بعد",
‎                "جاري فحص كرت الشبكة اللاسلكي وتحديث تعريفات النظام.",
‎                "", "صيانة برمجية ونظام", "Maintenance", "Unpaid", "لم يُحدد بعد",
                str(today_date - timedelta(days=1)), "خالد الشمري", "90 ر.س",
                append_history(
                    append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
‎                    "الصيانة",
‎                    "الجهاز قيد الفحص الفني.",
                ),
                str(today_date + timedelta(days=1)), "0", "1", "[]",
                "0", "90",
            ),
            (
                "TK-40103", "لينا الشهري", "سالم الدوسري", "0544433221", "SN-LN-48290",
‎                "كمبيوتر مكتبي", "Lenovo",
‎                "8 جيجابايت | قرص صلب تقليدي | 8 سنوات",
‎                "يصدر صوت طقطقة من الداخل ولا يقلع إلى النظام.",
‎                "لم يُسجل بعد",
‎                "تم فحص القرص الميكانيكي ويوصى بالترقية إلى قرص تخزين سريع.",
‎                "", "توصية باستبدال الجهاز", "Maintenance", "Unpaid", "لم يُحدد بعد",
                str(today_date - timedelta(days=3)), "عبدالله الحربي", "350 ر.س",
                append_history(
                    append_history("[]", "الاستقبال", "تم تسجيل الجهاز وإصدار إيصال متابعة."),
‎                    "الصيانة",
‎                    "تم تحويل التذكرة إلى قسم الصيانة للفحص.",
                ),
                str(today_date - timedelta(days=1)), "0", "1", "[]",
                "250", "100",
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
        sample_tickets,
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
        "returning_cust_alert": (
‎            "⭐ **عميل متكرر مسجل مسبقاً!** تم العثور على **{cnt}** "
‎            "زيارة/تذكرة سابقة (تطابق عبر: **{reasons}**)."
        ),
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
‎            "كسر في الشاشة / اللمس",
‎            "ضعف أو تلف البطارية",
‎            "عطل في منفذ الشحن",
‎            "بطء النظام / فورمات وبرمجة",
‎            "ارتفاع الحرارة وتنظيف داخلي",
‎            "الجهاز لا يعمل نهائياً",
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
        "saved_rec_moved_msg": (
‎            "✅ تم حفظ التذكرة `{tid}` ونقلها إلى **الصيانة** "
‎            "— اختر **«🔧 الصيانة»** من شريط الأقسام بالأعلى للمتابعة."
        ),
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
‎            "مرحباً {cust}، تم استلام جهازك ({dev}) في مركز الصيانة.\n"
‎            "رقم التذكرة: {tid}\n"
‎            "موعد التسليم المتوقع: {exp}\n"
‎            "شكراً لثقتك بنا."
        ),
        "wa_bill_template": (
‎            "مرحباً {cust}، جهازك ({dev}) جاهز للاستلام.\n"
‎            "رقم التذكرة: {tid}\n"
‎            "ما تم إنجازه: {rep}\n"
‎            "الإجمالي شامل الضريبة (15%): {total}\n"
‎            "حالة الدفع: {pay}"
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
‎            "فحص الشحن والبطارية",
‎            "اختبار الشاشة واللمس",
‎            "اختبار الكاميرا والصوت",
‎            "اختبار الشبكة والواي فاي",
‎            "تنظيف الجهاز وإزالة البصمات",
        ],
        "cost_sec": "#### 2️⃣ تفصيل التكلفة (قطع الغيار + أجور الصيانة) والتقرير الفني",
        "decision_lbl": "الإجراء / التشخيص النهائي",
        "decision_opts": [
‎            "إصلاح عطل / استبدال قطعة",
‎            "صيانة برمجية ونظام",
‎            "صيانة وقائية وتنظيف",
‎            "توصية باستبدال الجهاز",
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
        "saved_diag_moved_msg": (
‎            "✅ تم حفظ عمل الفني للتذكرة `{tid}` ونقلها إلى **الحساب** "
‎            "— اختر **«💳 الحساب»** من شريط الأقسام بالأعلى."
        ),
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
        "bill_summary_line": (
‎            "**قطع الغيار:** `{parts}` &nbsp;|&nbsp; **أجور الصيانة:** `{labor}` "
            "&nbsp;|&nbsp; **الخصم:** `{disc}` &nbsp;|&nbsp; **ضريبة 15%:** `{vat}` "
            "&nbsp;|&nbsp; **الإجمالي النهائي:** `{total}`"
        ),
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
‎            "منصة متكاملة لإدارة مراكز الصيانة والدعم الفني تربط الاستقبال بالصيانة والحساب "
‎            "والإدارة في مسار رقمي موحد مع فحص الجودة، تنبيهات مواعيد التسليم، والفوترة الضريبية."
        ),
        "mgr_creds_title": "#### 🔑 بيانات دخول قسم المدير (لمسؤولي التوظيف والمستعرضين)",
        "mgr_pin_line": "**رقم الدخول الخاص بالمدير:** `{pin}`",
        "mgr_pin_hint": "انتقل إلى قسم «المدير» وأدخل الرقم أعلاه لتجربة التحليلات المالية، حساب صافي الأرباح، تصدير البيانات، والتقرير الموحد.",
        "feats_title": "#### ✨ أبرز الإضافات والمزايا التشغيلية:",
        "feats": [
‎            "- **تفصيل قطع الغيار وأجور اليد:** فصل تكلفة القطع عن أجور الصيانة لحساب صافي الأرباح بدقة في لوحة المدير.",
‎            "- **مراقبة مواعيد التسليم:** تنبيهات تلقائية للتذاكر المتأخرة أو المستحقة اليوم.",
‎            "- **إشعارات واتساب الجاهزة:** إرسال تفاصيل الاستلام أو الفاتورة الضريبية للعميل بضغطة زر.",
‎            "- **سجل العميل المتكرر وفحص الجودة:** كشف الزيارات السابقة وتوثيق اختبارات الجهاز قبل التسليم.",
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
        "returning_cust_alert": (
            "⭐ **Returning Customer/Device Detected!** Found **{cnt}** "
            "previous visit(s) (matched by: **{reasons}**)."
        ),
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
        "quick_issues_lbl": (
            "Quick Common Fault Tags "
            "(auto-appended to description):"
        ),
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
        "rec_hist_fmt": "Ticket opened & tracking receipt issued -> {stage} (Technician: {tech})",
        "saved_rec_msg": "✅ Ticket `{tid}` saved and tracking receipt generated.",
        "saved_rec_moved_msg": (
            "✅ Ticket `{tid}` saved and routed to **Maintenance** "
            "— select **«🔧 Maintenance»** from the top bar."
        ),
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
        "no_maint_tickets": "📭 No tickets assigned to Maintenance right now. Switch to «🛎️ Reception» to create one.",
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
        "qa_prefix": "QA",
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
        "maint_hist_fmt": "Technician ({tech}): {rep} | Cost: {cost} -> {stage}",
        "saved_diag_msg": "✅ Technician work saved for ticket `{tid}`.",
        "saved_diag_moved_msg": (
            "✅ Technician work saved for `{tid}` and routed to **Billing** "
            "— select **«💳 Billing»** from the top bar."
        ),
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
        "bill_summary_line": (
            "**Spare Parts:** `{parts}` &nbsp;|&nbsp; **Labor Fee:** `{labor}` "
            "&nbsp;|&nbsp; **Discount:** `{disc}` &nbsp;|&nbsp; **15% VAT:** `{vat}` "
            "&nbsp;|&nbsp; **Grand Total:** `{total}`"
        ),
        "pay_status": "Payment Status",
        "pay_opts": ["Unpaid", "Paid"],
        "pay_method_lbl": "Payment Method",
        "move_stage": "Keep in Billing or return to Maintenance:",
        "bill_stage_choices": ["Billing", "Maintenance"],
        "save_bill_btn": "💾 Save Invoice & Payment Status",
        "bill_hist_fmt": "Payment: {pay} ({meth}) — Grand Total incl. VAT: {total}",
        "bill_saved_msg": "✅ Invoice `{tid}` saved ({pay}).",
        "print_btn": "🖨️ Preview & Print Tax Invoice",
        "hide_print_btn": "✖️ Hide Invoice",
        "mgr_title": "🔐 Manager — Financial Analytics, Net Profit & Full Control",
        "mgr_warn": "Restricted to Manager access. Recruiters can view the demo PIN under «About».",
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
        "mgr_cost_lbl": "Amount / Cost (SAR)",
        "mgr_new_cust_def": "New Customer",
        "mgr_new_issue_def": "Reported device issue",
        "mgr_new_dec_def": "Part Replacement / Repair",
        "mgr_new_note_def": "Created from Manager dashboard.",
        "mgr_create_btn": "➕ Create Ticket in System",
        "mgr_new_hist_fmt": "Created from Manager dashboard in {stage}",
        "mgr_created_msg": "✅ Created ticket `{tid}` in `{stage}`.",
        "mgr_edit_sec": "#### 🛠️ Full Edit & Routing Control for Any Ticket",
        "mgr_pick_edit": "Select customer / ticket to manage or edit:",
        "mgr_stage_lbl": "Route Ticket to Department",
        "mgr_specs_lbl": "Device Specs",
        "mgr_rep_lbl": "Technician Work Done (Written)",
        "mgr_notes_lbl": "Notes & Technical Report",
        "mgr_save_edit_btn": "💾 Save All Ticket Changes",
        "mgr_edit_hist_fmt": "Admin update -> Stage: {stage} | Tech: {tech} | Payment: {pay}",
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
            "An end-to-end helpdesk & maintenance operations platform connecting Reception, "
            "Maintenance, Billing, and Management with QA checklists, SLA delivery alerts, "
            "and 15% VAT tax invoicing."
        ),
        "mgr_creds_title": "#### 🔑 Manager Access Credentials (For Recruiters & Reviewers)",
        "mgr_pin_line": "**Manager Access PIN:** `{pin}`",
        "mgr_pin_hint": "Switch to «Manager» and enter the PIN above to explore financial KPIs, net profit tracking, CSV export, and the master report.",
        "feats_title": "#### ✨ Newly Added Operational Features:",
        "feats": [
            "- **Itemized Parts & Labor Billing:** Separates spare parts cost from labor fees to calculate net profit automatically in the Manager dashboard.",
            "- **Delivery SLA Tracking:** Flags overdue and due-today devices across Reception, Maintenance, and Management.",
            "- **One-Click WhatsApp Updates:** Generates ready-to-send intake and pickup/invoice messages for customers.",
            "- **Returning Customer History & QA:** Detects repeat visits at intake and enforces quality checks before billing.",
        ],
    },
}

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

if "active_dept_idx" not in st.session_state:
    st.session_state.active_dept_idx = 0


def set_flag(key_name, val):
    st.session_state[key_name] = val


def switch_language(new_lang):
    st.session_state.lang = new_lang


st.markdown('<div class="lang-bar-anchor"></div>', unsafe_allow_html=True)
lang_col1, lang_col2 = st.columns(2)
with lang_col1:
    st.button(
        "🇸🇦 العربية",
        type="primary" if st.session_state.lang == "ar" else "secondary",
        use_container_width=True,
        key="btn_lang_ar",
        on_click=switch_language,
        args=("ar",),
    )
with lang_col2:
    st.button(
        "🇬🇧 English",
        type="primary" if st.session_state.lang == "en" else "secondary",
        use_container_width=True,
        key="btn_lang_en",
        on_click=switch_language,
        args=("en",),
    )

cur_lang = st.session_state.lang
t = TEXTS[cur_lang]
tech_options = TECH_OPTIONS_BY_LANG[cur_lang]
border_prop = "border-right: 5px solid #818cf8;" if t["dir"] == "rtl" else "border-left: 5px solid #818cf8;"

st.markdown(
    f"""
    <style>
    :root, html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        color-scheme: light !important;
    }}

    html, body, .stApp, [data-testid="stAppViewContainer"],
    [data-testid="stMain"], [data-testid="stMainBlockContainer"], .block-container {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Tahoma, Arial, sans-serif !important;
        color: #0f172a !important;
    }}

    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background: radial-gradient(circle at top right, #eef2ff 0%, #f8fafc 45%, #f1f5f9 100%) !important;
    }}

    header[data-testid="stHeader"] {{
        direction: ltr !important;
        background: rgba(248, 250, 252, 0.9) !important;
        backdrop-filter: blur(8px);
    }}

    .block-container,
    [data-testid="stMainBlockContainer"] {{
        max-width: 860px;
        padding-top: 0.9rem;
        padding-bottom: 3.5rem;
    }}

    [data-testid="stHorizontalBlock"],
    [data-testid="stVerticalBlock"],
    [data-testid="stMarkdownContainer"],
    [data-testid="stHeading"],
    [data-testid="stHeadingWithActionElements"],
    [data-testid="stExpander"],
    [data-testid="stExpander"] summary,
    [data-testid="stCheckbox"],
    [data-testid="stCheckbox"] label,
    [data-testid="stWidgetLabel"],
    [data-testid="stCaptionContainer"],
    [data-testid="stAlertContainer"],
    .stMarkdown,
    .stMarkdown p,
    .stMarkdown li,
    h1, h2, h3, h4 {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        color: #0f172a;
    }}

    [data-baseweb="layer"],
    [data-baseweb="popover"],
    [data-baseweb="slider"],
    [data-baseweb="calendar"] {{
        direction: ltr !important;
    }}

    [data-testid="stElementContainer"]:has(.lang-bar-anchor) + [data-testid="stElementContainer"] [data-testid="stHorizontalBlock"],
    .element-container:has(.lang-bar-anchor) + .element-container [data-testid="stHorizontalBlock"] {{
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        gap: 10px !important;
        margin-bottom: 6px !important;
    }}
    [data-testid="stElementContainer"]:has(.lang-bar-anchor) + [data-testid="stElementContainer"] [data-testid="stColumn"],
    .element-container:has(.lang-bar-anchor) + .element-container [data-testid="stColumn"] {{
        flex: 1 1 50% !important;
        min-width: 0 !important;
    }}

    .app-banner {{
        direction: {t["dir"]};
        text-align: {t["align"]};
        background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #3730a3 100%) !important;
        color: #ffffff !important;
        padding: 20px 22px;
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
        font-size: 21px;
        font-weight: 800;
        line-height: 1.35;
    }}
    .app-banner p {{
        margin: 0;
        color: #c7d2fe !important;
        font-size: 13px;
        line-height: 1.5;
    }}

    div[data-testid="stRadio"] > div[role="radiogroup"] {{
        direction: {t["dir"]} !important;
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 6px !important;
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 14px !important;
        padding: 6px !important;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05) !important;
        margin-bottom: 8px !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label {{
        flex: 1 1 auto !important;
        justify-content: center !important;
        background: #f8fafc !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        margin: 0 !important;
        cursor: pointer !important;
        transition: all 0.15s ease !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label > div:first-child {{
        display: none !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label p {{
        font-weight: 700 !important;
        font-size: 13px !important;
        color: #334155 !important;
        text-align: center !important;
        margin: 0 !important;
        white-space: nowrap !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:hover {{
        background: #eef2ff !important;
        border-color: #c7d2fe !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) {{
        background: linear-gradient(135deg, #4f46e5 0%, #3730a3 100%) !important;
        border-color: transparent !important;
        box-shadow: 0 4px 12px rgba(79, 70, 229, 0.28) !important;
    }}
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) p {{
        color: #ffffff !important;
    }}

    .active-strip {{
        direction: {t["dir"]};
        text-align: {t["align"]};
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 14px;
        background: linear-gradient(90deg, #eef2ff 0%, #f5f3ff 100%) !important;
        border: 1px solid #c7d2fe !important;
        border-inline-start: 4px solid #4f46e5 !important;
        border-radius: 12px;
        padding: 10px 14px;
        margin-top: 6px;
        margin-bottom: 14px;
        font-size: 13px;
        color: #1e1b4b !important;
        box-shadow: 0 2px 6px rgba(79, 70, 229, 0.06);
    }}
    .strip-item {{
        display: inline-flex;
        align-items: center;
        gap: 4px;
        white-space: nowrap;
    }}
    .pill-id {{
        background: #4f46e5 !important;
        color: #ffffff !important;
        padding: 2px 10px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 12px;
    }}

    div[data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 16px !important;
        padding: 8px !important;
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
    .stButton > button,
    .stDownloadButton > button {{
        width: 100%;
        min-height: 44px;
        font-size: 13.5px;
        font-weight: 700;
        border-radius: 12px;
        background-color: #ffffff !important;
        color: #1e1b4b !important;
        border: 1.5px solid #cbd5e1 !important;
        transition: all 0.15s ease;
    }}
    .stButton > button:hover,
    .stDownloadButton > button:hover {{
        border-color: #4f46e5 !important;
        background-color: #eef2ff !important;
        color: #3730a3 !important;
    }}

    div[data-testid="stMetric"] {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-top: 3.5px solid #4f46e5 !important;
        border-radius: 14px;
        padding: 12px 14px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }}
    div[data-testid="stMetricValue"] {{
        font-size: 17px;
        font-weight: 800;
        color: #1e1b4b !important;
        white-space: normal !important;
        overflow-wrap: anywhere !important;
    }}
    div[data-testid="stMetricLabel"] {{
        color: #64748b !important;
        font-size: 12px;
        font-weight: 600;
    }}

    [data-testid="stWidgetLabel"] {{
        width: 100% !important;
    }}
    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    textarea,
    input {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        border-radius: 10px !important;
        border-color: #cbd5e1 !important;
        background-color: #f8fafc !important;
        color: #0f172a !important;
    }}
    ul[role="listbox"], li[role="option"] {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        background-color: #ffffff !important;
        color: #0f172a !important;
    }}

    [data-testid="stCode"] pre,
    [data-testid="stCode"] code {{
        direction: {t["dir"]} !important;
        text-align: {t["align"]} !important;
        white-space: pre-wrap !important;
    }}

    .audit-item {{
        direction: {t["dir"]};
        text-align: {t["align"]};
        background: #f8fafc !important;
        border: 1px solid #e2e8f0 !important;
        border-inline-start: 3.5px solid #6366f1 !important;
        border-radius: 8px;
        padding: 8px 12px;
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

df_all = fetch_all_tickets_df().copy()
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
        dev_summary = f"{tr_val(cur_row.get('device_type', '-'), cur_lang)} - {tr_val(cur_row.get('brand', '-'), cur_lang)}"
        st.markdown(
            f"""
            <div class="active-strip">
                {t["active_ticket_bar"].format(
                    tid=html.escape(str(cur_row.get("ticket_id", "-"))),
                    cust=html.escape(tr_val(cur_row.get("customer_name", "-"), cur_lang)),
                    dev=html.escape(dev_summary),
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

selected_dept_idx = st.radio(
    "dept_nav",
    options=list(range(len(t["dept_tabs"]))),
    index=st.session_state.active_dept_idx,
    format_func=lambda idx: t["dept_tabs"][idx],
    horizontal=True,
    label_visibility="collapsed",
    key="dept_nav_radio",
)
st.session_state.active_dept_idx = selected_dept_idx

# ==========================================
‎# 0. الاستقبال / Reception
# ==========================================
if selected_dept_idx == 0:
    st.subheader(t["rec_title"])
    st.caption(t["rec_caption"])

    active_new_id = st.session_state.draft_ticket_id
    st.success(t["new_tid_msg"].format(tid=active_new_id))

    with st.container(border=True):
        c_nm, c_st = st.columns(2)
        with c_nm:
            customer_name = st.text_input(t["cust_name"], t["default_cust"], key=f"rec_cust_name_{cur_lang}")
        with c_st:
            reception_staff = st.text_input(t["rec_staff"], t["default_staff"], key=f"rec_staff_name_{cur_lang}")

        c_ph, c_sn = st.columns(2)
        with c_ph:
            customer_phone = st.text_input(t["mobile"], "0501234567", key="rec_phone").strip()
        with c_sn:
            device_sn = st.text_input(t["sn"], "SN-77412908", key="rec_sn").strip()

        prev_visits, match_reasons = detect_returning_tickets(
            df_all, customer_name, customer_phone, device_sn, cur_lang
        )
        if not prev_visits.empty:
            reasons_txt = " / ".join(match_reasons)
            st.warning(t["returning_cust_alert"].format(cnt=len(prev_visits), reasons=reasons_txt))
            with st.expander(t["returning_hist_title"].format(cnt=len(prev_visits)), expanded=True):
                for _, pv in prev_visits.iterrows():
                    st.markdown(
                        f"- **{pv['ticket_id']}** ({pv['ticket_date']} | {pv['stage_disp']}): "
                        f"**{tr_val(pv['customer_name'], cur_lang)}** (`{pv['customer_phone']}` | `{pv['device_sn']}`) — "
                        f"{tr_val(pv['device_type'], cur_lang)} - {tr_val(pv['brand'], cur_lang)} | "
                        f"_{tr_val(pv['customer_issue'], cur_lang)}_ → **{tr_val(pv['repaired_text'], cur_lang)}** "
                        f"(`{format_currency_str(pv['cost_est'], cur_lang)}`)"
                    )

        lang_brands_map = DEVICE_BRANDS[cur_lang]
        device_type_options = list(lang_brands_map.keys())

        c_ty, c_br = st.columns(2)
        with c_ty:
            device_type = st.selectbox(t["dev_type"], device_type_options, key=f"rec_dev_type_{cur_lang}")
        with c_br:
            matching_brands = lang_brands_map[device_type]
            brand = st.selectbox(t["brand"], matching_brands, key=f"rec_brand_{cur_lang}")

        st.markdown(t["rec_specs_sec"])
        mobile_mode = is_mobile_or_tablet(device_type)
        device_age = st.slider(t["age_lbl"], 0, 15, 2, key="rec_age")
        c_r, c_s = st.columns(2)
        if mobile_mode:
            with c_r:
                spec_a = st.selectbox(t["cap_lbl_mob"], t["cap_opts_mob"], index=2, key=f"rec_cap_{cur_lang}")
            with c_s:
                spec_b = st.selectbox(t["os_lbl_mob"], t["os_opts_mob"], key=f"rec_os_{cur_lang}")
        else:
            with c_r:
                spec_a = st.selectbox(t["ram_lbl"], t["ram_opts"], index=1, key=f"rec_ram_{cur_lang}")
            with c_s:
                spec_b = st.selectbox(t["stor_lbl"], t["stor_opts_pc"], key=f"rec_stor_{cur_lang}")

        c_dt, c_exp = st.columns(2)
        with c_dt:
            ticket_date = st.date_input(t["rec_date"], datetime.now().date(), key="rec_date")
        with c_exp:
            expected_delivery = st.date_input(
                t["exp_delivery_lbl"],
                (datetime.now() + timedelta(days=2)).date(),
                key="rec_exp_del",
            )

        quick_faults = st.multiselect(
            t["quick_issues_lbl"],
            t["quick_issues_opts"],
            placeholder=t["ms_placeholder"],
            key=f"rec_q_faults_{cur_lang}",
        )
        initial_note = st.text_area(
            t["init_note"],
            placeholder=t["init_note_ph"],
            key=f"rec_init_note_{cur_lang}",
        )
        go_to_maint = st.checkbox(t["go_maint"], value=True, key="rec_go_maint")

        assigned_tech = t["default_tech"]
        if go_to_maint:
            tech_choice = st.selectbox(t["assign_tech_lbl"], tech_options, key=f"rec_tech_sel_{cur_lang}")
            if tech_choice == t["other_tech_opt"]:
                assigned_tech = (
                    st.text_input(
                        t["custom_tech_lbl"],
                        value=t["default_tech"],
                        key=f"rec_tech_custom_{cur_lang}",
                    ).strip()
                    or t["default_tech"]
                )
            else:
                assigned_tech = tech_choice

        if st.button(t["save_rec_btn"], type="primary", use_container_width=True, key="rec_save_btn"):
            if not customer_name.strip():
                st.error(t["missing_cust_err"])
            else:
                next_stage = "Maintenance" if go_to_maint else "Reception"
                tags_prefix = f"[{' + '.join(quick_faults)}] " if quick_faults else ""
                raw_issue = (
                    initial_note.strip()
                    if initial_note.strip()
                    else ("" if quick_faults else t["default_rec_note"])
                )
                issue_val = f"{tags_prefix}{raw_issue}".strip()

                age_unit = (
‎                    "سنوات"
                    if cur_lang == "ar" and device_age != 1
                    else ("سنة" if cur_lang == "ar" else "yrs")
                )
                specs_val = f"{spec_a} | {spec_b} | {device_age} {age_unit}"
                sn_clean = normalize_digits(device_sn) or f"SN-{random.randint(100000, 999999)}"

                init_hist = append_history(
                    "[]",
                    t["depts"][0],
                    t["rec_hist_fmt"].format(stage=t["stage_lbl"][next_stage], tech=assigned_tech),
                )

                cur = conn.cursor()
                cur.execute("""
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
                    reception_staff.strip() or t["default_staff"],
                    normalize_digits(customer_phone) or "-",
                    sn_clean,
                    device_type,
                    brand,
                    specs_val,
                    issue_val,
                    t["repaired_empty_msg"],
                    "",
                    "",
                    tr_val("Pending", cur_lang),
                    next_stage,
                    "Unpaid",
                    t["unassigned_method"],
                    str(ticket_date),
                    assigned_tech,
                    format_sar(0, cur_lang),
                    init_hist,
                    str(expected_delivery),
                    "0",
                    "1",
                    "[]",
                    "0",
                    "0",
                ))
                conn.commit()
                invalidate_tickets_cache()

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
        if st.button(t["load_demo"], use_container_width=True, key="rec_load_demo"):
            load_demo_data()
            st.rerun()
    else:
        q_track = st.text_input(t["track_search"], key="track_q")
        track_df = df_all.copy()
        if q_track.strip():
            q_s = normalize_digits(q_track.strip())
            cust_tr_series = track_df["customer_name"].apply(lambda x: tr_val(x, cur_lang))
            m = (
                track_df["ticket_id"].str.contains(q_s, case=False, na=False)
                | track_df["customer_name"].str.contains(q_s, case=False, na=False)
                | cust_tr_series.str.contains(q_s, case=False, na=False)
                | track_df["customer_phone"].str.contains(q_s, case=False, na=False)
            )
            track_df = track_df[m]

        if not track_df.empty:
            disp_src = track_df.copy()
            disp_src["customer_name_v"] = disp_src["customer_name"].apply(lambda x: tr_val(x, cur_lang))
            disp_src["device_type_v"] = disp_src["device_type"].apply(lambda x: tr_val(x, cur_lang))
            disp_src["device_specs_v"] = disp_src["device_specs"].apply(lambda x: tr_val(x, cur_lang))
            disp_src["expected_delivery_v"] = disp_src["expected_delivery"].apply(
                lambda x: x if str(x or "").strip() else "-"
            )

            if cur_lang == "ar":
                disp_df = disp_src.rename(columns={
                    "ticket_id": "رقم التذكرة",
                    "customer_name_v": "اسم العميل",
                    "device_type_v": "نوع الجهاز",
                    "device_specs_v": "مواصفات الجهاز",
                    "expected_delivery_v": "التسليم المتوقع",
                    "stage_disp": "القسم الحالي",
                })
                render_responsive_table(
                    disp_df[["رقم التذكرة", "اسم العميل", "نوع الجهاز", "مواصفات الجهاز", "التسليم المتوقع", "القسم الحالي"]],
                    is_rtl=True,
                    badge_cols={"القسم الحالي"},
                    id_cols={"رقم التذكرة"},
                )
            else:
                disp_df = disp_src.rename(columns={
                    "ticket_id": "Ticket ID",
                    "customer_name_v": "Customer",
                    "device_type_v": "Device",
                    "device_specs_v": "Device Specs",
                    "expected_delivery_v": "Est. Delivery",
                    "stage_disp": "Stage",
                })
                render_responsive_table(
                    disp_df[["Ticket ID", "Customer", "Device", "Device Specs", "Est. Delivery", "Stage"]],
                    is_rtl=False,
                    badge_cols={"Stage"},
                    id_cols={"Ticket ID"},
                )

            rec_ids = track_df["ticket_id"].tolist()
            rec_def = 0
            if st.session_state.current_ticket_id in rec_ids:
                rec_def = rec_ids.index(st.session_state.current_ticket_id)

            def fmt_track_opt(tid):
                r = track_df[track_df["ticket_id"] == tid].iloc[0]
                return f"{r['ticket_id']} | {tr_val(r['customer_name'], cur_lang)} — {tr_val(r['device_type'], cur_lang)}"

            picked_rec_id = st.selectbox(
                t["track_pick"],
                rec_ids,
                index=rec_def,
                format_func=fmt_track_opt,
                key="rec_pick_track",
            )
            r_row = track_df[track_df["ticket_id"] == picked_rec_id].iloc[0].to_dict()

            del_st = get_delivery_state(r_row.get("expected_delivery"), r_row.get("pay_code"))
            if del_st == "overdue":
                st.error(t["overdue_badge"].format(exp=r_row.get("expected_delivery", "-")))
            elif del_st == "today":
                st.warning(t["due_today_badge"].format(exp=r_row.get("expected_delivery", "-")))

            tc1, tc2 = st.columns(2)
            with tc1:
                st.button(
                    t["show_track_card_btn"],
                    type="primary",
                    use_container_width=True,
                    key="rec_show_card",
                    on_click=set_flag,
                    args=("show_tracking_card", True),
                )
            with tc2:
                if st.session_state.show_tracking_card:
                    st.button(
                        t["hide_track_card_btn"],
                        use_container_width=True,
                        key="rec_hide_card",
                        on_click=set_flag,
                        args=("show_tracking_card", False),
                    )

            if st.session_state.show_tracking_card:
                render_unified_document_card(
                    r_row,
                    r_row["stage_disp"],
                    is_rtl=(cur_lang == "ar"),
                    mode="tracking",
                )

            with st.expander(t["wa_rec_title"], expanded=False):
                dev_str = f"{tr_val(r_row.get('device_type', '-'), cur_lang)} - {tr_val(r_row.get('brand', '-'), cur_lang)}"
                wa_rec_msg = t["wa_rec_template"].format(
                    cust=tr_val(r_row.get("customer_name", "-"), cur_lang),
                    dev=dev_str,
                    tid=r_row.get("ticket_id", "-"),
                    exp=r_row.get("expected_delivery") or "-",
                )
                st.code(wa_rec_msg, language=None)
                render_whatsapp_button(
                    t["wa_open_btn"],
                    build_whatsapp_url(r_row.get("customer_phone"), wa_rec_msg),
                )

            with st.container(border=True):
                st.markdown(f"**{t['timeline_title']}**")
                for h_item in parse_history(r_row.get("status_history", "[]")):
                    st.markdown(
                        f'<div class="audit-item">{html.escape(tr_history_item(h_item, cur_lang))}</div>',
                        unsafe_allow_html=True,
                    )

# ==========================================
‎# 1. الصيانة / Maintenance
# ==========================================
elif selected_dept_idx == 1:
    st.subheader(t["maint_title"])
    st.caption(t["maint_caption"])

    maint_df = df_all[df_all["stage_code"] == "Maintenance"].copy() if not df_all.empty else pd.DataFrame()

    if maint_df.empty:
        st.info(t["no_maint_tickets"])
        if df_all.empty and st.button(t["load_demo"], use_container_width=True, key="maint_load_demo"):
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
            c_n = tr_val(r["customer_name"], cur_lang)
            d_t = tr_val(r["device_type"], cur_lang)
            b_n = tr_val(r["brand"], cur_lang)
            return f"{flag}{r['ticket_id']} | {c_n} — {d_t} ({b_n})"

        chosen_id = st.selectbox(
            t["pick_ticket_maint"],
            ticket_ids,
            index=default_idx,
            format_func=fmt_maint,
            key="maint_sel_tid",
        )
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
                    tech=tr_val(row.get("technician_name") or t["default_tech"], cur_lang),
                )
            )
            st.write(
                t["cust_info_line"].format(
                    cust=tr_val(row.get("customer_name", "-"), cur_lang),
                    staff=tr_val(row.get("reception_staff", "-"), cur_lang),
                    phone=row.get("customer_phone", "-"),
                )
            )
            st.write(
                t["dev_info_line"].format(
                    dtype=tr_val(row.get("device_type", "-"), cur_lang),
                    brand=tr_val(row.get("brand", "-"), cur_lang),
                    sn=row.get("device_sn", "-"),
                )
            )
            st.write(t["specs_info_line"].format(specs=tr_val(row.get("device_specs", "-"), cur_lang)))
            st.warning(t["cust_issue_box"].format(issue=tr_val(row.get("customer_issue", "-"), cur_lang)))
            st.success(t["repaired_box"].format(rep=tr_val(row.get("repaired_text", "-"), cur_lang)))
            if row.get("tech_notes"):
                st.info(t["prev_notes"].format(notes=tr_val(row.get("tech_notes", ""), cur_lang)))

        with st.container(border=True):
            st.markdown(t["repair_write_sec"])
            cur_rep = str(row.get("repaired_text", ""))
            empty_markers = [
‎                "لم يُسجل عمل الفني بعد",
                "No technician work logged yet",
‎                "لم يُسجل بعد",
                "Not logged yet",
            ]
            default_rep_val = "" if cur_rep in empty_markers else tr_val(cur_rep, cur_lang)
            repaired_input = st.text_area(
                t["repaired_lbl"],
                value=default_rep_val,
                placeholder=t["repaired_ph"],
                key=f"m_rep_{chosen_id}_{cur_lang}",
            )

            existing_qa = [tr_val(q, cur_lang) for q in parse_history(row.get("qa_checks", "[]"))]
            valid_qa_defaults = [q for q in existing_qa if q in t["qa_opts"]]
            qa_selected = st.multiselect(
                t["qa_lbl"],
                t["qa_opts"],
                default=valid_qa_defaults,
                placeholder=t["ms_placeholder"],
                key=f"m_qa_{chosen_id}_{cur_lang}",
            )

            st.markdown(t["cost_sec"])
            dec_idx = 0
            cur_dec_tr = tr_val(row.get("decision"), cur_lang)
            if cur_dec_tr in t["decision_opts"]:
                dec_idx = t["decision_opts"].index(cur_dec_tr)
            decision_val = st.selectbox(
                t["decision_lbl"],
                t["decision_opts"],
                index=dec_idx,
                key=f"m_dec_{chosen_id}_{cur_lang}",
            )

            existing_parts = parse_sar_amount(row.get("parts_cost"))
            existing_labor = parse_sar_amount(row.get("labor_cost"))
            if existing_parts == 0 and existing_labor == 0:
                fallback_base = parse_sar_amount(row.get("cost_est"))
                existing_labor = fallback_base if fallback_base > 0 else 100.0

            c_p, c_l = st.columns(2)
            with c_p:
                parts_in = st.number_input(
                    t["parts_cost_lbl"],
                    min_value=0.0,
                    step=10.0,
                    value=float(existing_parts),
                    key=f"m_parts_{chosen_id}",
                )
            with c_l:
                labor_in = st.number_input(
                    t["labor_cost_lbl"],
                    min_value=0.0,
                    step=10.0,
                    value=float(existing_labor),
                    key=f"m_labor_{chosen_id}",
                )

            p_num, l_num, sub_num, _, _, _ = compute_billing_totals(parts_in, labor_in, 0.0, False)
            st.caption(t["base_sub_preview"].format(sub=format_sar(sub_num, cur_lang)))

            tech_person = st.text_input(
                t["tech_lbl"],
                value=tr_val(row.get("technician_name") or t["default_tech"], cur_lang),
                key=f"m_tech_{chosen_id}_{cur_lang}",
            )
            tech_notes = st.text_area(
                t["tech_notes_lbl"],
                value=tr_val(row.get("tech_notes") or "", cur_lang) if row.get("tech_notes") else "",
                key=f"m_notes_{chosen_id}_{cur_lang}",
            )
            send_to_billing = st.checkbox(t["send_bill"], value=True, key=f"m_bill_{chosen_id}")

            if st.button(t["save_diag_btn"], type="primary", use_container_width=True, key=f"m_save_{chosen_id}"):
                rep_final = repaired_input.strip() if repaired_input.strip() else t["repaired_empty_msg"]
                if qa_selected:
                    qa_tag = f" [{t['qa_prefix']}: {len(qa_selected)}/{len(t['qa_opts'])}]"
                    if "[QA:" not in rep_final and "[فحص الجودة:" not in rep_final:
                        rep_final = f"{rep_final}{qa_tag}"
                new_stage = "Billing" if send_to_billing else "Maintenance"
                base_cost_str = format_sar(sub_num, cur_lang)
                upd_hist = append_history(
                    row.get("status_history", "[]"),
                    t["depts"][1],
                    t["maint_hist_fmt"].format(
                        tech=tech_person.strip(),
                        rep=rep_final[:45],
                        cost=base_cost_str,
                        stage=t["stage_lbl"][new_stage],
                    ),
                )

                cur = conn.cursor()
                cur.execute("""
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
                    tech_person.strip() or t["default_tech"],
                    base_cost_str,
                    str(p_num),
                    str(l_num),
                    json.dumps(qa_selected, ensure_ascii=False),
                    upd_hist,
                    chosen_id,
                ))
                conn.commit()
                invalidate_tickets_cache()
                st.session_state.current_ticket_id = chosen_id
                st.session_state.flash_notice = (
                    t["saved_diag_moved_msg"].format(tid=chosen_id)
                    if send_to_billing
                    else t["saved_diag_msg"].format(tid=chosen_id)
                )
                st.rerun()

# ==========================================
‎# 2. الحساب / Billing
# ==========================================
elif selected_dept_idx == 2:
    st.subheader(t["bill_title"])
    st.caption(t["bill_caption"])

    billing_pool = df_all[df_all["stage_code"] == "Billing"].copy() if not df_all.empty else pd.DataFrame()

    if billing_pool.empty:
        st.info(t["no_bill_tickets"])
        if df_all.empty and st.button(t["load_demo"], type="primary", use_container_width=True, key="bill_load_demo"):
            load_demo_data()
            st.rerun()
    else:
        bill_total_val = sum(parse_sar_amount(x) for x in billing_pool["cost_est"])
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(t["m_in_bill"], len(billing_pool))
        m2.metric(t["m_paid"], len(billing_pool[billing_pool["pay_code"] == "Paid"]))
        m3.metric(t["m_unpaid"], len(billing_pool[billing_pool["pay_code"] == "Unpaid"]))
        m4.metric(t["m_bill_rev"], format_sar(bill_total_val, cur_lang))

        pay_filter_sel = st.selectbox(t["filter_pay_lbl"], t["pay_filter_opts"], key=f"bill_pay_filter_{cur_lang}")

        filtered_bill = billing_pool.copy()
        if pay_filter_sel == t["pay_filter_opts"][1]:
            filtered_bill = filtered_bill[filtered_bill["pay_code"] == "Unpaid"]
        elif pay_filter_sel == t["pay_filter_opts"][2]:
            filtered_bill = filtered_bill[filtered_bill["pay_code"] == "Paid"]

        st.markdown(t["bill_table_title"])
        if filtered_bill.empty:
            st.info(t["no_matching_bills"])
        else:
            b_tbl = filtered_bill.copy()
            b_tbl["customer_name_v"] = b_tbl["customer_name"].apply(lambda x: tr_val(x, cur_lang))
            b_tbl["repaired_text_v"] = b_tbl["repaired_text"].apply(lambda x: tr_val(x, cur_lang))
            b_tbl["cost_est_v"] = b_tbl["cost_est"].apply(lambda x: format_currency_str(x, cur_lang))
            b_tbl["payment_method_v"] = b_tbl["payment_method"].apply(lambda x: tr_val(x, cur_lang))

            if cur_lang == "ar":
                disp_bill = b_tbl.rename(columns={
                    "ticket_id": "رقم التذكرة",
                    "customer_name_v": "اسم العميل",
                    "repaired_text_v": "ما عمله الفني",
                    "cost_est_v": "الإجمالي",
                    "pay_disp": "حالة الدفع",
                    "payment_method_v": "طريقة الدفع",
                })
                render_responsive_table(
                    disp_bill[["رقم التذكرة", "اسم العميل", "ما عمله الفني", "الإجمالي", "حالة الدفع", "طريقة الدفع"]],
                    is_rtl=True,
                    badge_cols={"حالة الدفع"},
                    id_cols={"رقم التذكرة"},
                )
            else:
                disp_bill = b_tbl.rename(columns={
                    "ticket_id": "Ticket ID",
                    "customer_name_v": "Customer",
                    "repaired_text_v": "Technician Work",
                    "cost_est_v": "Total",
                    "pay_disp": "Payment",
                    "payment_method_v": "Method",
                })
                render_responsive_table(
                    disp_bill[["Ticket ID", "Customer", "Technician Work", "Total", "Payment", "Method"]],
                    is_rtl=False,
                    badge_cols={"Payment"},
                    id_cols={"Ticket ID"},
                )

        bill_ids = billing_pool["ticket_id"].tolist()
        bill_default = 0
        if st.session_state.current_ticket_id in bill_ids:
            bill_default = bill_ids.index(st.session_state.current_ticket_id)

        st.markdown(t["bill_mgmt"])

        def fmt_bill(tid):
            r = billing_pool[billing_pool["ticket_id"] == tid].iloc[0]
            return f"{r['ticket_id']} | {tr_val(r['customer_name'], cur_lang)} ({r['pay_disp']})"

        with st.container(border=True):
            bill_id = st.selectbox(
                t["pick_ticket_bill"],
                bill_ids,
                index=bill_default,
                format_func=fmt_bill,
                key="bill_sel_tid",
            )
            st.session_state.current_ticket_id = bill_id
            brow = billing_pool[billing_pool["ticket_id"] == bill_id].iloc[0]

            raw_parts = parse_sar_amount(brow.get("parts_cost"))
            raw_labor = parse_sar_amount(brow.get("labor_cost"))
            raw_disc = parse_sar_amount(brow.get("discount_val"))
            if raw_parts == 0 and raw_labor == 0:
                raw_labor = parse_sar_amount(brow.get("cost_est"))

            c_pt, c_lb, c_disc = st.columns(3)
            with c_pt:
                b_parts_in = st.number_input(
                    t["parts_bill_lbl"],
                    min_value=0.0,
                    step=10.0,
                    value=float(raw_parts),
                    key=f"b_parts_{bill_id}",
                )
            with c_lb:
                b_labor_in = st.number_input(
                    t["labor_bill_lbl"],
                    min_value=0.0,
                    step=10.0,
                    value=float(raw_labor),
                    key=f"b_labor_{bill_id}",
                )
            with c_disc:
                disc_in = st.number_input(
                    t["discount_lbl"],
                    min_value=0.0,
                    step=5.0,
                    value=float(raw_disc),
                    key=f"b_disc_{bill_id}",
                )

            c_pay, c_meth = st.columns(2)
            with c_pay:
                pay_default_idx = 1 if brow.get("pay_code") == "Paid" else 0
                new_pay_lbl = st.selectbox(
                    t["pay_status"],
                    t["pay_opts"],
                    index=pay_default_idx,
                    key=f"b_pay_{bill_id}_{cur_lang}",
                )
                new_pay_db = "Paid" if new_pay_lbl == t["pay_opts"][1] else "Unpaid"
            with c_meth:
                meth_idx = 0
                cur_meth_tr = tr_val(brow.get("payment_method"), cur_lang)
                if cur_meth_tr in t["pay_methods"]:
                    meth_idx = t["pay_methods"].index(cur_meth_tr)
                new_method = st.selectbox(
                    t["pay_method_lbl"],
                    t["pay_methods"],
                    index=meth_idx,
                    key=f"b_meth_{bill_id}_{cur_lang}",
                )

            apply_vat = st.checkbox(
                t["vat_chk_lbl"],
                value=(str(brow.get("vat_included", "1")).strip() != "0"),
                key=f"b_vat_{bill_id}",
            )
            parts_v, labor_v, sub_v, disc_v, vat_v, grand_v = compute_billing_totals(
                b_parts_in, b_labor_in, disc_in, apply_vat
            )
            final_total_str = format_sar(grand_v, cur_lang)

            st.info(
                t["bill_summary_line"].format(
                    parts=format_sar(parts_v, cur_lang),
                    labor=format_sar(labor_v, cur_lang),
                    disc=format_sar(disc_v, cur_lang),
                    vat=format_sar(vat_v, cur_lang),
                    total=final_total_str,
                )
            )

            move_stage_lbl = st.selectbox(
                t["move_stage"],
                t["bill_stage_choices"],
                index=0,
                key=f"b_stg_{bill_id}_{cur_lang}",
            )
            stage_to_db = "Billing" if move_stage_lbl == t["bill_stage_choices"][0] else "Maintenance"

            if st.button(t["save_bill_btn"], type="primary", use_container_width=True, key=f"b_save_{bill_id}"):
                pay_hist = append_history(
                    brow.get("status_history", "[]"),
                    t["depts"][2],
                    t["bill_hist_fmt"].format(pay=new_pay_lbl, meth=new_method, total=final_total_str),
                )
                cur = conn.cursor()
                cur.execute("""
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
                invalidate_tickets_cache()
                st.session_state.current_ticket_id = bill_id
                st.session_state.flash_notice = t["bill_saved_msg"].format(tid=bill_id, pay=new_pay_lbl)
                st.rerun()

            b_act1, b_act2 = st.columns(2)
            with b_act1:
                st.button(
                    t["print_btn"],
                    use_container_width=True,
                    key="bill_show_card",
                    on_click=set_flag,
                    args=("show_invoice_panel", True),
                )
            with b_act2:
                if st.session_state.show_invoice_panel:
                    st.button(
                        t["hide_print_btn"],
                        use_container_width=True,
                        key="bill_hide_card",
                        on_click=set_flag,
                        args=("show_invoice_panel", False),
                    )

        with st.expander(t["wa_bill_title"], expanded=False):
            dev_b_str = f"{tr_val(brow.get('device_type', '-'), cur_lang)} - {tr_val(brow.get('brand', '-'), cur_lang)}"
            wa_bill_msg = t["wa_bill_template"].format(
                cust=tr_val(brow.get("customer_name", "-"), cur_lang),
                dev=dev_b_str,
                tid=brow.get("ticket_id", "-"),
                rep=tr_val(brow.get("repaired_text", "-"), cur_lang),
                total=final_total_str,
                pay=new_pay_lbl,
            )
            st.code(wa_bill_msg, language=None)
            render_whatsapp_button(
                t["wa_open_btn"],
                build_whatsapp_url(brow.get("customer_phone"), wa_bill_msg),
            )

        if st.session_state.show_invoice_panel:
            render_unified_document_card(
                brow.to_dict(),
                move_stage_lbl,
                is_rtl=(cur_lang == "ar"),
                mode="billing",
                pay_label=new_pay_lbl,
                method_label=new_method,
                final_amount=final_total_str,
                is_paid=(new_pay_db == "Paid"),
                parts_str=format_sar(parts_v, cur_lang),
                labor_str=format_sar(labor_v, cur_lang),
                discount_str=format_sar(disc_v, cur_lang),
                vat_str=format_sar(vat_v, cur_lang),
                apply_vat_flag=apply_vat,
            )

# ==========================================
‎# 3. المدير / Manager
# ==========================================
elif selected_dept_idx == 3:
    st.subheader(t["mgr_title"])

    if not st.session_state.manager_unlocked:
        st.warning(t["mgr_warn"])
        entered_pin = st.text_input(t["pin_lbl"], type="password", placeholder=t["pin_ph"], key="mgr_pin_input")
        if st.button(t["unlock_btn"], type="primary", use_container_width=True, key="mgr_unlock_btn"):
            if entered_pin.strip() == MANAGER_PIN:
                st.session_state.manager_unlocked = True
                st.success(t["pin_ok"])
                st.rerun()
            else:
                st.error(t["pin_err"])
    else:
        st.button(
            t["lock_btn"],
            use_container_width=True,
            key="mgr_lock_btn",
            on_click=set_flag,
            args=("manager_unlocked", False),
        )

        st.markdown("---")
        st.caption(t["mgr_caption"])

        if df_all.empty:
            st.info(t["no_tickets"])
            if st.button(t["load_demo"], type="primary", use_container_width=True, key="mgr_empty_demo"):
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
            m3.metric(t["m_total_rev"], format_sar(total_rev_all, cur_lang))

            m4, m5, m6 = st.columns(3)
            m4.metric(t["m_collected_rev"], format_sar(collected_rev_all, cur_lang))
            m5.metric(t["m_parts_total"], format_sar(total_parts_all, cur_lang))
            m6.metric(t["m_net_profit"], format_sar(net_profit_collected, cur_lang))

            sn_clean_series = df_all["device_sn"].fillna("").astype(str).str.strip()
            valid_sns = sn_clean_series[~sn_clean_series.isin(["", "-"])]
            repeated_sn = valid_sns.value_counts()
            repeated_sn = repeated_sn[repeated_sn > 1]
            if not repeated_sn.empty:
                items_txt = ", ".join([f"{sn} ({cnt} {t['rep_times']})" for sn, cnt in repeated_sn.items()])
                st.warning(t["rep_sn"] + items_txt)

            c_ch1, c_ch2 = st.columns(2)
            with c_ch1:
                stage_counts = df_all["stage_disp"].value_counts()
                render_distribution_bars(stage_counts, t["chart_stage"], "#4f46e5", is_rtl=(cur_lang == "ar"))
            with c_ch2:
                tech_series = df_all["technician_name"].apply(lambda x: tr_val(x, cur_lang))
                tech_counts = tech_series.value_counts()
                render_distribution_bars(tech_counts, t["chart_tech"], "#7c3aed", is_rtl=(cur_lang == "ar"))

            st.markdown("---")
            st.markdown(t["mgr_all_inv_sec"])
            with st.container(border=True):
                ac_b1, ac_b2, ac_b3 = st.columns(3)
                with ac_b1:
                    st.button(
                        t["mgr_all_inv_show"],
                        type="primary",
                        use_container_width=True,
                        key="mgr_show_all_inv_btn",
                        on_click=set_flag,
                        args=("show_mgr_all_invoice", True),
                    )
                with ac_b2:
                    if st.session_state.show_mgr_all_invoice:
                        st.button(
                            t["mgr_all_inv_hide"],
                            use_container_width=True,
                            key="mgr_hide_all_inv_btn",
                            on_click=set_flag,
                            args=("show_mgr_all_invoice", False),
                        )
                with ac_b3:
                    csv_df = df_all.drop(
                        columns=["stage_code", "pay_code", "stage_disp", "pay_disp", "del_state", "priority"],
                        errors="ignore",
                    ).copy()
                    tr_cols = [
                        "customer_name", "reception_staff", "device_type", "brand",
                        "device_specs", "customer_issue", "repaired_text", "tech_notes",
                        "decision", "payment_method", "technician_name",
                    ]
                    for col_c in tr_cols:
                        if col_c in csv_df.columns:
                            csv_df[col_c] = csv_df[col_c].apply(lambda x: tr_val(x, cur_lang))
                    csv_df["stage"] = df_all["stage_disp"]
                    csv_df["payment_status"] = df_all["pay_disp"]
                    csv_df["cost_est"] = csv_df["cost_est"].apply(lambda x: format_currency_str(x, cur_lang))
                    csv_export = csv_df.to_csv(index=False).encode("utf-8-sig")
                    st.download_button(
                        label=t["mgr_export_csv"],
                        data=csv_export,
                        file_name=f"helpdesk_tickets_{cur_lang}_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv",
                        use_container_width=True,
                        key="mgr_csv_dl",
                    )

                if st.session_state.show_mgr_all_invoice:
                    render_all_customers_single_invoice(df_all, is_rtl=(cur_lang == "ar"))

            st.markdown("---")
            st.markdown(t["mgr_edit_sec"])

            mgr_all_ids = df_all["ticket_id"].tolist()
            mgr_def_idx = 0
            if st.session_state.current_ticket_id in mgr_all_ids:
                mgr_def_idx = mgr_all_ids.index(st.session_state.current_ticket_id)

            def fmt_mgr_ticket(tid):
                r = df_all[df_all["ticket_id"] == tid].iloc[0]
                return f"{tr_val(r['customer_name'], cur_lang)} | {r['ticket_id']} — {r['stage_disp']} ({r['pay_disp']})"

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
                ek = f"{edit_tid}_{cur_lang}"

                ec1, ec2 = st.columns(2)
                with ec1:
                    ed_cust = st.text_input(
                        t["cust_name"],
                        value=tr_val(erow.get("customer_name") or "", cur_lang),
                        key=f"ed_cust_{ek}",
                    )
                    ed_phone = st.text_input(
                        t["mobile"],
                        value=str(erow.get("customer_phone") or ""),
                        key=f"ed_phone_{ek}",
                    )
                    ed_sn = st.text_input(
                        t["sn"],
                        value=str(erow.get("device_sn") or ""),
                        key=f"ed_sn_{ek}",
                    )
                with ec2:
                    ed_staff = st.text_input(
                        t["rec_staff"],
                        value=tr_val(erow.get("reception_staff") or "", cur_lang),
                        key=f"ed_staff_{ek}",
                    )
                    ed_tech = st.text_input(
                        t["tech_lbl"],
                        value=tr_val(erow.get("technician_name") or t["default_tech"], cur_lang),
                        key=f"ed_tech_{ek}",
                    )
                    ed_specs = st.text_input(
                        t["mgr_specs_lbl"],
                        value=tr_val(erow.get("device_specs") or "", cur_lang),
                        key=f"ed_specs_{ek}",
                    )

                ec3, ec4 = st.columns(2)
                with ec3:
                    stage_idx_now = {"Reception": 0, "Maintenance": 1, "Billing": 2}.get(
                        erow.get("stage_code", "Reception"), 0
                    )
                    ed_stage_lbl = st.selectbox(
                        t["mgr_stage_lbl"],
                        t["stage_opts"],
                        index=stage_idx_now,
                        key=f"ed_stage_{ek}",
                    )
                    ed_stage_db = {
‎                        "الاستقبال": "Reception", "الصيانة": "Maintenance", "الحساب": "Billing",
                        "Reception": "Reception", "Maintenance": "Maintenance", "Billing": "Billing",
                    }[ed_stage_lbl]
                with ec4:
                    pay_idx_now = 1 if erow.get("pay_code") == "Paid" else 0
                    ed_pay_lbl = st.selectbox(
                        t["pay_status"],
                        t["pay_opts"],
                        index=pay_idx_now,
                        key=f"ed_pay_{ek}",
                    )
                    ed_pay_db = "Paid" if ed_pay_lbl == t["pay_opts"][1] else "Unpaid"

                raw_ed_parts = parse_sar_amount(erow.get("parts_cost"))
                raw_ed_labor = parse_sar_amount(erow.get("labor_cost"))
                raw_ed_disc = parse_sar_amount(erow.get("discount_val"))
                if raw_ed_parts == 0 and raw_ed_labor == 0:
                    raw_ed_labor = parse_sar_amount(erow.get("cost_est"))

                ep1, ep2, ep3 = st.columns(3)
                with ep1:
                    ed_parts_in = st.number_input(
                        t["parts_bill_lbl"],
                        min_value=0.0,
                        step=10.0,
                        value=float(raw_ed_parts),
                        key=f"ed_parts_{ek}",
                    )
                with ep2:
                    ed_labor_in = st.number_input(
                        t["labor_bill_lbl"],
                        min_value=0.0,
                        step=10.0,
                        value=float(raw_ed_labor),
                        key=f"ed_labor_{ek}",
                    )
                with ep3:
                    ed_disc_in = st.number_input(
                        t["discount_lbl"],
                        min_value=0.0,
                        step=5.0,
                        value=float(raw_ed_disc),
                        key=f"ed_disc_{ek}",
                    )

                ed_vat_chk = st.checkbox(
                    t["vat_chk_lbl"],
                    value=(str(erow.get("vat_included", "1")).strip() != "0"),
                    key=f"ed_vat_{ek}",
                )
                p_amt, l_amt, _, d_amt, v_amt, new_cost_num = compute_billing_totals(
                    ed_parts_in, ed_labor_in, ed_disc_in, ed_vat_chk
                )
                ed_final_str = format_sar(new_cost_num, cur_lang)

                st.info(
                    t["bill_summary_line"].format(
                        parts=format_sar(p_amt, cur_lang),
                        labor=format_sar(l_amt, cur_lang),
                        disc=format_sar(d_amt, cur_lang),
                        vat=format_sar(v_amt, cur_lang),
                        total=ed_final_str,
                    )
                )

                ed_issue = st.text_input(
                    t["init_note"],
                    value=tr_val(erow.get("customer_issue") or "", cur_lang),
                    key=f"ed_issue_{ek}",
                )
                ed_rep = st.text_input(
                    t["mgr_rep_lbl"],
                    value=tr_val(erow.get("repaired_text") or "", cur_lang),
                    key=f"ed_rep_{ek}",
                )
                ed_dec = st.text_input(
                    t["mgr_decision_lbl"],
                    value=tr_val(erow.get("decision") or "", cur_lang),
                    key=f"ed_dec_{ek}",
                )
                ed_notes = st.text_area(
                    t["mgr_notes_lbl"],
                    value=tr_val(erow.get("tech_notes") or "", cur_lang) if erow.get("tech_notes") else "",
                    key=f"ed_notes_{ek}",
                )

                if st.button(
                    t["mgr_save_edit_btn"],
                    type="primary",
                    use_container_width=True,
                    key=f"mgr_save_edit_submit_{ek}",
                ):
                    mgr_hist = append_history(
                        erow.get("status_history", "[]"),
                        t["depts"][3],
                        t["mgr_edit_hist_fmt"].format(
                            stage=ed_stage_lbl,
                            tech=ed_tech.strip(),
                            pay=ed_pay_lbl,
                        ),
                    )
                    cur = conn.cursor()
                    cur.execute("""
                        UPDATE tickets
                        SET customer_name = ?, reception_staff = ?, customer_phone = ?,
                            device_sn = ?, device_specs = ?, customer_issue = ?,
                            repaired_text = ?, decision = ?, stage = ?,
                            payment_status = ?, technician_name = ?, cost_est = ?,
                            parts_cost = ?, labor_cost = ?, discount_val = ?,
                            vat_included = ?, tech_notes = ?, status_history = ?
                        WHERE ticket_id = ?
                    """, (
                        ed_cust.strip() or erow.get("customer_name", "-"),
                        ed_staff.strip(),
                        normalize_digits(ed_phone.strip()),
                        normalize_digits(ed_sn.strip()),
                        ed_specs.strip(),
                        ed_issue.strip(),
                        ed_rep.strip(),
                        ed_dec.strip(),
                        ed_stage_db,
                        ed_pay_db,
                        ed_tech.strip(),
                        ed_final_str,
                        str(p_amt),
                        str(l_amt),
                        str(d_amt),
                        "1" if ed_vat_chk else "0",
                        ed_notes.strip(),
                        mgr_hist,
                        edit_tid,
                    ))
                    conn.commit()
                    invalidate_tickets_cache()
                    st.session_state.flash_notice = t["mgr_saved_edit_msg"].format(
                        tid=edit_tid, stage=ed_stage_lbl
                    )
                    st.rerun()

                mgr_card_mode_lbl = st.selectbox(
                    t["mgr_preview_type"],
                    t["mgr_preview_opts"],
                    key=f"mgr_card_mode_{ek}",
                )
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
                    st.button(
                        t["mgr_show_card_btn"],
                        use_container_width=True,
                        key=f"mgr_show_single_card_btn_{ek}",
                        on_click=set_flag,
                        args=("show_mgr_card", True),
                    )
                with mc2:
                    if st.session_state.show_mgr_card:
                        st.button(
                            t["mgr_hide_card_btn"],
                            use_container_width=True,
                            key=f"mgr_hide_single_card_btn_{ek}",
                            on_click=set_flag,
                            args=("show_mgr_card", False),
                        )

                if st.session_state.show_mgr_card:
                    render_unified_document_card(
                        preview_row,
                        ed_stage_lbl,
                        is_rtl=(cur_lang == "ar"),
                        mode="billing" if is_bill_preview else "tracking",
                        pay_label=ed_pay_lbl,
                        method_label=tr_val(str(erow.get("payment_method") or "-"), cur_lang),
                        final_amount=ed_final_str,
                        is_paid=(ed_pay_db == "Paid"),
                        parts_str=format_sar(p_amt, cur_lang),
                        labor_str=format_sar(l_amt, cur_lang),
                        discount_str=format_sar(d_amt, cur_lang),
                        vat_str=format_sar(v_amt, cur_lang),
                        apply_vat_flag=ed_vat_chk,
                    )

            st.markdown("---")
            st.markdown(t["mgr_add_sec"])
            with st.container(border=True):
                ac1, ac2 = st.columns(2)
                with ac1:
                    add_cust = st.text_input(t["cust_name"], t["mgr_new_cust_def"], key=f"add_cust_{cur_lang}")
                    add_phone = st.text_input(t["mobile"], "0500000000", key="add_phone")
                    add_sn = st.text_input(t["sn"], "SN-900100", key="add_sn")
                with ac2:
                    add_staff = st.text_input(t["rec_staff"], t["default_staff"], key=f"add_staff_{cur_lang}")
                    add_stage_lbl = st.selectbox(
                        t["mgr_target_stage"],
                        t["stage_opts"],
                        index=1,
                        key=f"add_stage_{cur_lang}",
                    )
                    add_cost = st.number_input(
                        t["mgr_cost_lbl"],
                        min_value=0.0,
                        step=10.0,
                        value=150.0,
                        key=f"add_cost_{cur_lang}",
                    )

                lang_brands_map = DEVICE_BRANDS[cur_lang]
                add_dtype = st.selectbox(t["dev_type"], list(lang_brands_map.keys()), key=f"add_dtype_{cur_lang}")
                add_brand = st.selectbox(t["brand"], lang_brands_map[add_dtype], key=f"add_brand_{cur_lang}")
                add_specs = st.text_input(
                    t["mgr_specs_lbl"],
‎                    "128 جيجابايت | نظام أندرويد | 2 سنوات" if cur_lang == "ar" else "128 GB | Android | 2 yrs",
                    key=f"add_specs_{cur_lang}",
                )
                add_issue = st.text_input(t["init_note"], t["mgr_new_issue_def"], key=f"add_issue_{cur_lang}")
                add_dec = st.text_input(t["mgr_decision_lbl"], t["mgr_new_dec_def"], key=f"add_dec_{cur_lang}")

                if st.button(t["mgr_create_btn"], use_container_width=True, key="mgr_create_submit"):
                    new_mgr_tid = generate_unique_ticket_id()
                    add_stage_db = {
‎                        "الاستقبال": "Reception", "الصيانة": "Maintenance", "الحساب": "Billing",
                        "Reception": "Reception", "Maintenance": "Maintenance", "Billing": "Billing",
                    }[add_stage_lbl]
                    new_hist = append_history(
                        "[]",
                        t["depts"][3],
                        t["mgr_new_hist_fmt"].format(stage=add_stage_lbl),
                    )
                    _, _, _, _, _, add_grand = compute_billing_totals(0.0, add_cost, 0.0, True)
                    cur = conn.cursor()
                    cur.execute("""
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
                        add_cust.strip() or t["mgr_new_cust_def"],
                        add_staff.strip() or t["default_staff"],
                        normalize_digits(add_phone.strip()) or "-",
                        normalize_digits(add_sn.strip()) or f"SN-{random.randint(100000, 999999)}",
                        add_dtype,
                        add_brand,
                        add_specs.strip(),
                        add_issue.strip(),
                        t["repaired_empty_msg"],
                        t["mgr_new_note_def"],
                        "",
                        add_dec.strip(),
                        add_stage_db,
                        "Unpaid",
                        t["unassigned_method"],
                        str(datetime.now().date()),
                        t["default_tech"],
                        format_sar(add_grand, cur_lang),
                        new_hist,
                        str((datetime.now() + timedelta(days=2)).date()),
                        "0",
                        "1",
                        "[]",
                        "0",
                        str(float(add_cost)),
                    ))
                    conn.commit()
                    invalidate_tickets_cache()
                    st.session_state.current_ticket_id = new_mgr_tid
                    st.session_state.mgr_last_picked_tid = new_mgr_tid
                    st.session_state.flash_notice = t["mgr_created_msg"].format(
                        tid=new_mgr_tid, stage=add_stage_lbl
                    )
                    st.rerun()

            st.markdown("---")
            search_q = st.text_input(t["search_lbl"], key="mgr_search_q")
            f1, f2 = st.columns(2)
            mgr_stage = f1.selectbox(t["filt_dept"], [t["all_opt"]] + t["stage_opts"], key=f"mgr_filt_stg_{cur_lang}")
            mgr_pay = f2.selectbox(t["filt_pay"], [t["all_opt"]] + t["pay_opts"], key=f"mgr_filt_pay_{cur_lang}")

            mgr_df = df_all.copy()
            if search_q:
                q_m = normalize_digits(search_q.strip())
                m_cust_tr = mgr_df["customer_name"].apply(lambda x: tr_val(x, cur_lang))
                m_staff_tr = mgr_df["reception_staff"].apply(lambda x: tr_val(x, cur_lang))
                mask = (
                    mgr_df["ticket_id"].str.contains(q_m, case=False, na=False)
                    | mgr_df["customer_name"].str.contains(q_m, case=False, na=False)
                    | m_cust_tr.str.contains(q_m, case=False, na=False)
                    | mgr_df["reception_staff"].str.contains(q_m, case=False, na=False)
                    | m_staff_tr.str.contains(q_m, case=False, na=False)
                    | mgr_df["customer_phone"].str.contains(q_m, case=False, na=False)
                    | mgr_df["device_sn"].str.contains(q_m, case=False, na=False)
                )
                mgr_df = mgr_df[mask]
            if mgr_stage != t["all_opt"]:
                mgr_df = mgr_df[mgr_df["stage_disp"] == mgr_stage]
            if mgr_pay != t["all_opt"]:
                mgr_df = mgr_df[mgr_df["pay_disp"] == mgr_pay]

            mgr_disp = mgr_df.copy()
            mgr_disp["customer_name_v"] = mgr_disp["customer_name"].apply(lambda x: tr_val(x, cur_lang))
            mgr_disp["device_type_v"] = mgr_disp["device_type"].apply(lambda x: tr_val(x, cur_lang))
            mgr_disp["brand_v"] = mgr_disp["brand"].apply(lambda x: tr_val(x, cur_lang))
            mgr_disp["technician_name_v"] = mgr_disp["technician_name"].apply(lambda x: tr_val(x, cur_lang))
            mgr_disp["cost_est_v"] = mgr_disp["cost_est"].apply(lambda x: format_currency_str(x, cur_lang))
            mgr_disp["expected_delivery_v"] = mgr_disp["expected_delivery"].apply(
                lambda x: x if str(x or "").strip() else "-"
            )

            if cur_lang == "ar":
                mgr_tbl = mgr_disp.rename(columns={
                    "ticket_id": "رقم التذكرة",
                    "customer_name_v": "العميل",
                    "customer_phone": "الجوال",
                    "device_type_v": "الجهاز",
                    "brand_v": "الماركة",
                    "device_sn": "الرقم التسلسلي",
                    "stage_disp": "القسم",
                    "pay_disp": "الدفع",
                    "technician_name_v": "الفني",
                    "cost_est_v": "الإجمالي",
                    "expected_delivery_v": "التسليم المتوقع",
                })
                ar_cols = [
‎                    "رقم التذكرة", "العميل", "الجوال", "الجهاز", "الماركة",
‎                    "الرقم التسلسلي", "القسم", "الدفع", "الفني", "الإجمالي", "التسليم المتوقع",
                ]
                render_responsive_table(
                    mgr_tbl[ar_cols],
                    is_rtl=True,
                    badge_cols={"القسم", "الدفع"},
                    id_cols={"رقم التذكرة"},
                )
            else:
                mgr_tbl = mgr_disp.rename(columns={
                    "ticket_id": "Ticket ID",
                    "customer_name_v": "Customer",
                    "customer_phone": "Mobile",
                    "device_type_v": "Device",
                    "brand_v": "Brand",
                    "device_sn": "S/N",
                    "stage_disp": "Stage",
                    "pay_disp": "Payment",
                    "technician_name_v": "Technician",
                    "cost_est_v": "Total",
                    "expected_delivery_v": "Est. Delivery",
                })
                en_cols = [
                    "Ticket ID", "Customer", "Mobile", "Device", "Brand",
                    "S/N", "Stage", "Payment", "Technician", "Total", "Est. Delivery",
                ]
                render_responsive_table(
                    mgr_tbl[en_cols],
                    is_rtl=False,
                    badge_cols={"Stage", "Payment"},
                    id_cols={"Ticket ID"},
                )

            def fmt_del_opt(tid):
                r = df_all[df_all["ticket_id"] == tid].iloc[0]
                return f"{r['ticket_id']} | {tr_val(r['customer_name'], cur_lang)} ({tr_val(r['device_type'], cur_lang)})"

            del_id = st.selectbox(
                t["pick_del"],
                df_all["ticket_id"].tolist(),
                format_func=fmt_del_opt,
                key="mgr_del_sel",
            )

            if st.button(t["del_btn"], use_container_width=True, key="mgr_del_btn"):
                cur = conn.cursor()
                cur.execute("DELETE FROM tickets WHERE ticket_id = ?", (del_id,))
                conn.commit()
                invalidate_tickets_cache()
                if st.session_state.current_ticket_id == del_id:
                    st.session_state.current_ticket_id = None
                if st.session_state.mgr_last_picked_tid == del_id:
                    st.session_state.mgr_last_picked_tid = None
                st.session_state.flash_notice = t["del_msg"].format(tid=del_id)
                st.rerun()

            if st.button(t["add_demo"], use_container_width=True, key="mgr_add_demo_btn"):
                load_demo_data()
                st.rerun()

            if st.button(t["clear_all"], use_container_width=True, key="mgr_clear_all_btn"):
                cur = conn.cursor()
                cur.execute("DELETE FROM tickets")
                conn.commit()
                invalidate_tickets_cache()
                st.session_state.current_ticket_id = None
                st.session_state.mgr_last_picked_tid = None
                st.session_state.show_mgr_card = False
                st.session_state.show_mgr_all_invoice = False
                st.rerun()

# ==========================================
‎# 4. نبذة عن الموقع / About
# ==========================================
elif selected_dept_idx == 4:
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
