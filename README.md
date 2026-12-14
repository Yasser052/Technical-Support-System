# 🏢 Maintenance & Technical Support Centers Management System
### نظام إدارة مراكز الصيانة والدعم الفني

### 🌐 عرض حي وتجربة النظام (Live Demo)
🔗 **[اضغط هنا لتجربة النظام مباشرة](https://technical-support-system1.streamlit.app)**  
🔑 **رمز دخول لوحة المدير للتجربة:** `MGR-2026`

---

An end-to-end IT Helpdesk & Maintenance Operations Management Platform built with **Python, Streamlit, and SQLite**. It connects **Reception → Maintenance → Billing → Management** into a single digital workflow—from device intake and tracking receipts to QA checklists, 15% VAT tax invoicing, WhatsApp customer updates, and net profit analytics.

---

### 🎯 Project Idea & Problem Solved

Traditional maintenance centers struggle with fragmented paper logs, lost fault details, manual tax calculations, and missed delivery deadlines. This system solves these challenges through:

* **Unified Ticket Lifecycle (`TK-XXXXX`):** One tracking ID follows the device across all departments with zero duplicate data entry.
* **Timestamped Audit Log:** Automatically records every status change, responsible department, and action timestamp.
* **Automated 15% VAT Tax Invoicing:** Separates spare parts from labor fees, applies discounts and VAT, and generates print-ready HTML/CSS documents.
* **Bilingual UI (Arabic / English):** Instant switching with full directional layout support (`RTL` / `LTR`).

---

### ⚙️ Core Modules & Workflow

**1️⃣ Reception (`الاستقبال`)**
* Registers customer info, device specifications, serial number/IMEI, and expected delivery date.
* **Returning Customer Auto-Detection:** Alerts staff immediately if previous visits exist under the same phone or serial number.
* Provides quick fault tags, direct technician assignment, printable tracking receipts, and one-click WhatsApp confirmation messages.

**2️⃣ Maintenance (`الصيانة`)**
* Displays complete intake history and reported issues.
* **Pre-Delivery QA Checklist:** Verifies battery/charging, display/touch, camera/audio, Wi-Fi/network, and device sanitization.
* Separates **Spare Parts Cost** from **Labor Fees** before forwarding tickets to Billing.

**3️⃣ Billing (`الحساب`)**
* Real-time summary cards (Total Invoices, Paid, Unpaid, Total Value).
* **Smart Tax Calculator:** Computes subtotal, discount, 15% VAT, and grand total automatically across multiple payment methods (Mada, Cash, Card, Bank Transfer).
* Generates print-ready **Service Tax Invoices** (with a 30-day warranty) and ready-to-send WhatsApp pickup notices.

**4️⃣ Manager Dashboard (`المدير`)**
* **PIN-Protected Executive View** with financial KPIs: Total Billed Value, Collected Revenue, Parts Cost, and **Collected Net Profit**.
* **SLA & Repeat Alerts:** Flags overdue deliveries and recurring serial numbers.
* Interactive bar charts for department workload and technician productivity, full CRUD ticket management, master financial statement, and UTF-8 CSV export.

---

### 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend & App Framework** | Python, Streamlit |
| **Database** | SQLite3 (with migration-safe `ALTER TABLE` schema updates) |
| **Data Processing** | Pandas, Regular Expressions (`re`), JSON |
| **Document Rendering** | Custom HTML5 / CSS3 (`RTL` & `LTR` Support, `@media print` Invoices) |

---

### 📂 Project Structure

```text
Technical-Support-System/
├── app.py              # Main Streamlit application & database logic
├── requirements.txt    # Python dependencies (streamlit, pandas)
└── README.md           # Project documentation