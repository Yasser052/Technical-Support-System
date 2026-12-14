# 🏢 Maintenance and Technical Support Centers Management System
### نظام إدارة مراكز الصيانة والدعم الفني
### 🌐 عرض حي وتجربة النظام (Live Demo)
🔗 **[اضغط هنا لتجربة النظام مباشرة](ضعhttps://technical-support-system1.streamlit.app)**
* **رمز دخول لوحة المدير للتجربة:** `MGR-2026` 

An end-to-end IT Helpdesk & Maintenance Operations Management Platform built with **Python**, **Streamlit**, and **SQLite**. It connects all center departments (**Reception, Maintenance, Billing, and Management**) into a unified digital workflow—starting from device intake and tracking receipt generation, through technical diagnosis and Quality Assurance (QA), to **15% VAT** tax invoicing and financial analytics.

---

## 📑 Table of Contents

- [🎯 Project Idea & Problem Solved](#project-idea)
- [🔄 System Workflow](#system-workflow)
- [⚙️ Core Modules & Features](#core-modules)
  - [1️⃣ Reception](#reception)
  - [2️⃣ Maintenance](#maintenance)
  - [3️⃣ Billing](#billing)
  - [4️⃣ Manager Dashboard](#manager-dashboard)
- [🛠️ Tech Stack](#tech-stack)
- [📂 Project Structure](#project-structure)

---

<a id="project-idea"></a>
## 🎯 Project Idea & Problem Solved

Traditional maintenance centers suffer from fragmented data across paper logs and disconnected files, leading to lost fault details, delayed device deliveries, and difficulty tracking payments and invoices.

This system provides a practical solution that ensures:
- **Unified Ticket ID (`TK-XXXXX`):** Accompanies the device across all departments without duplicate data entry.
- **Timestamped Audit Log:** Documents every action or update made to the device along with the timestamp and responsible department.
- **Accurate Tax Invoicing (`15% VAT`):** Automatically calculates discounts and taxes, generating print-ready HTML/CSS documents.
- **Bilingual Interface (`Arabic / English`):** Full directional support (`RTL / LTR`) and a responsive layout for desktop and mobile devices.

---

<a id="system-workflow"></a>
## 🔄 System Workflow

1. **Reception (`الاستقبال`)** → Registers customer/device details, checks returning history via Mobile/Serial Number, sets expected delivery date, and issues a printable **Tracking Receipt**.
2. **Maintenance (`الصيانة`)** → Reviews intake details, logs technical repairs/replaced parts, completes the **Pre-Delivery QA Checklist**, and sets base repair costs.
3. **Billing (`الحساب`)** → Applies discounts and **15% VAT**, records payment status/method (`Mada`, `Cash`, `Card`, `Bank Transfer`), and generates a printable **Service Tax Invoice** (with 30-day warranty).
4. **Manager Dashboard (`المدير`)** → PIN-protected executive analytics for revenue KPIs, technician output, repeated device alerts, master financial reporting, and **CSV** export.

---

<a id="core-modules"></a>
## ⚙️ Core Modules & Features

<a id="reception"></a>
### 1️⃣ Reception
- Records customer info, receptionist name, device type, brand, specifications, and `S/N / IMEI`.
- **Returning Customer Auto-Detection:** Alerts staff automatically if previous visits exist under the same phone or serial number.
- Quick fault tags (**Quick Fault Tags**) with direct technician assignment and routing to Maintenance.

<a id="maintenance"></a>
### 2️⃣ Maintenance
- Displays full intake context and reported device issues.
- **Pre-Delivery QA Checklist:** Verifies battery & charging, screen & touch, camera & audio, network/Wi-Fi, and device sanitization.
- Documents repair work and forwards tickets directly to Billing.

<a id="billing"></a>
### 3️⃣ Billing
- Real-time KPI summary (Total Invoices, Paid, Unpaid, Total Value).
- **Smart Tax Calculator:** Computes subtotal, discount, `15% VAT`, and grand total automatically.
- Generates print-ready **Service Tax Invoices**.

<a id="manager-dashboard"></a>
### 4️⃣ Manager Dashboard
- Protected by an access PIN (`MGR-2026`).
- **Financial KPIs:** Total tickets, urgent tickets, total billed value, and collected revenue.
- **Repeated Device Alerts:** Flags recurring serial numbers.
- Interactive bar charts for workload distribution and technician productivity.
- Full CRUD control (Create, Read, Update, Route, Delete) and one-click **UTF-8 CSV** export.

---

<a id="tech-stack"></a>
## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend & App Framework** | Python, Streamlit |
| **Database** | SQLite3 (with migration-safe `ALTER TABLE` schema updates) |
| **Data Processing** | Pandas, Regular Expressions (`re`), JSON |
| **Document Rendering** | Custom HTML5 / CSS3 (`RTL` & `LTR` Support, `@media print` Invoices) |

---

<a id="project-structure"></a>
## 📂 Project Structure

```text
├── .devcontainer/
│   └── devcontainer.json                 # GitHub Codespaces environment config
├── .streamlit/
│   └── config.toml                       # Streamlit theme and server configuration
├── app.py                                # Main Streamlit application (UI, DB, Logic, Invoices)
├── requirements.txt                      # Python dependencies
├── enterprise_helpdesk_lena_fix_v1.db    # Auto-generated SQLite database on first run
└── README.md                             # Project documentation
```