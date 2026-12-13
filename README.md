# 🏢 Maintenance and Technical Support Centers Management System
### نظام إدارة مراكز الصيانة والدعم الفني

An end-to-end IT Helpdesk & Maintenance Operations Management Platform built with **Python**, **Streamlit**, and **SQLite**. It connects all center departments (**Reception, Maintenance, Billing, and Management**) into a unified digital workflow—starting from device intake and tracking receipt generation, through technical diagnosis and Quality Assurance (QA), to **15% VAT** tax invoicing and financial analytics.

---

## 📑 Table of Contents

- [🎯 Project Idea & Problem Solved](#project-idea--problem-solved)
- [🔄 System Workflow](#system-workflow)
- [⚙️ Core Modules & Features](#core-modules--features)
  - [1️⃣ Reception](#1-reception)
  - [2️⃣ Maintenance](#2-maintenance)
  - [3️⃣ Billing](#3-billing)
  - [4️⃣ Manager Dashboard](#4-manager-dashboard)
- [🛠️ Tech Stack](#tech-stack)
- [📂 Project Structure](#project-structure)

---

## 🎯 Project Idea & Problem Solved

Traditional maintenance centers suffer from fragmented data across paper logs and disconnected files, leading to lost fault details, delayed device deliveries, and difficulty tracking payments and invoices.

This system provides a practical solution that ensures:
- **Unified Ticket ID (`TK-XXXXX`):** Accompanies the device across all departments without duplicate data entry.
- **Timestamped Audit Log:** Documents every action or update made to the device along with the timestamp and responsible department.
- **Accurate Tax Invoicing (`15% VAT`):** Automatically calculates discounts and taxes, generating print-ready HTML/CSS documents.
- **Bilingual Interface (`Arabic / English`):** Full directional support (`RTL / LTR`) and a responsive layout for desktop and mobile devices.

---

## 🔄 System Workflow

1. **Reception (`الاستقبال`)** → Registers customer/device details, checks returning history via Mobile/Serial Number, sets expected delivery date, and issues a printable **Tracking Receipt**.
2. **Maintenance (`الصيانة`)** → Reviews intake details, logs technical repairs/replaced parts, completes the **Pre-Delivery QA Checklist**, and sets base repair costs.
3. **Billing (`الحساب`)** → Applies discounts and **15% VAT**, records payment status/method (`Mada`, `Cash`, `Card`, `Bank Transfer`), and generates a printable **Service Tax Invoice** (with 30-day warranty).
4. **Manager Dashboard (`المدير`)** → PIN-protected executive analytics for revenue KPIs, technician output, repeated device alerts, master financial reporting, and **CSV** export.

---

## ⚙️ Core Modules & Features

### 1️⃣ Reception
- Records customer info, receptionist name, device type, brand, specifications, and `S/N / IMEI`.
- **Returning Customer Auto-Detection:** Alerts staff automatically if previous visits exist under the same phone or serial number.
- Quick fault tags (**Quick Fault Tags**) with direct technician assignment and routing to Maintenance.

### 2️⃣ Maintenance
- Displays full intake context and reported device issues.
- **Pre-Delivery QA Checklist:** Verifies battery & charging, screen & touch, camera & audio, network/Wi-Fi, and device sanitization.
- Documents repair work and forwards tickets directly to Billing.

### 3️⃣ Billing
- Real-time KPI summary (Total Invoices, Paid, Unpaid, Total Value).
- **Smart Tax Calculator:** Computes subtotal, discount, `15% VAT`, and grand total automatically.
- Generates print-ready **Service Tax Invoices**.

### 4️⃣ Manager Dashboard
- Protected by an access PIN (`MGR-2026`).
- **Financial KPIs:** Total tickets, urgent tickets, total billed value, and collected revenue.
- **Repeated Device Alerts:** Flags recurring serial numbers.
- Interactive bar charts for workload distribution and technician productivity.
- Full CRUD control (Create, Read, Update, Route, Delete) and one-click **UTF-8 CSV** export.

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend & App Framework** | Python, Streamlit |
| **Database** | SQLite3 (with migration-safe `ALTER TABLE` schema updates) |
| **Data Processing** | Pandas, Regular Expressions (`re`), JSON |
| **Document Rendering** | Custom HTML5 / CSS3 (`RTL` & `LTR` Support, `@media print` Invoices) |

---

## 📂 Project Structure

```text
├── app.py                              # Main Streamlit application (UI, DB, Logic, Invoices)
├── enterprise_helpdesk_lena_fix_v1.db  # Auto-generated SQLite database on first run
└── README.md                           # Project documentation
```