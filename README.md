# 🏦 Smart Banking & Accounts Management System

A full-featured desktop Banking Management System built with **Python** and **Tkinter**, designed around Object-Oriented Programming (OOP) principles, role-based access control (RBAC), and a bilingual interface (**English / Arabic**).

---

## ✨ Key Features

### 🔐 Security & Role-Based Access Control (RBAC)
* **Password Hashing:** Uses `PBKDF2-HMAC-SHA256` with random 16-byte salts (`100,000` iterations) and constant-time comparison (`hmac.compare_digest`).
* **Brute-Force Protection:** Automatic temporary account lockout (`60 seconds`) after `5` consecutive failed login attempts.
* **Two Distinct User Roles:**
  * **Admin (`admin`):** Full control over customer accounts, direct transfers, freeze/unfreeze actions, monthly interest/fee processing, user management, role toggling, password resets, analytics dashboard, and full backups.
  * **Regular User (`user`):** Self-registration, ownership verification to link existing accounts (via Account Number + 14-digit National ID), opening new/additional accounts, deposits, withdrawals, contact updates, and submitting transfer requests for admin approval.

### 💳 Account Management (OOP Architecture)
* **Encapsulation & Inheritance:** Built on a base `Account` class with protected balance manipulation (`__account_balance`) and specialized subclasses:
  * **Saving Account:** Applies configurable monthly interest (default `5%`) and enforces a minimum balance requirement (default `$500`).
  * **Checking Account:** Supports overdraft protection (default `$1,000` limit) and applies monthly administrative fees (default `$50`).
* **Account Freezing:** Frozen accounts automatically block all deposits, withdrawals, transfers, and edits while logging every unauthorized attempt in the transaction history.

### 💸 Transactions & Transfer Workflow
* **Direct Transfers (Admin):** Instant transfers between active accounts with recipient name verification.
* **Transfer Requests (User $\rightarrow$ Admin):** Regular users submit transfer requests (up to `5` pending requests per user) specifying the recipient account and amount. Admins review, approve (auto-executing the transfer), or reject requests with optional reasons.
* **Audit Trail:** Every operation (opening balance, deposit, withdrawal, transfer, freeze/unfreeze, data edit, blocked attempt) is timestamped and recorded in the account's transaction ledger.

### 📊 Reporting, Data Persistence & Export
* **Atomic JSON Storage:** Automatically persists users (`users_db.json`), accounts (`accounts_db.json`), and transfer requests (`requests_db.json`) using temporary file replacement (`os.replace`) to prevent data corruption, alongside automatic backup of corrupted files.
* **CSV Exports (Excel-Safe):** Export individual account statements, full account lists, or system-wide transaction logs to CSV with formula-injection protection and preserved leading zeros.
* **Bilingual UI (EN | AR):** Built-in RTL/LTR text formatting (`LRM`/`RLM` markers) and automatic Arabic-to-English digit normalization (`٠١٢٣` $\rightarrow$ `0123`).

---

## 🛠️ Tech Stack & Requirements

* **Language:** Python 3.8+
* **GUI Framework:** `tkinter` & `ttk` (Standard Library — no external GUI dependencies required)
* **Storage & Security:** `json`, `csv`, `hashlib`, `hmac`, `os`, `re`, `shutil`, `datetime`

---

## 📁 Project Structure

```text
├── bank_logic.py       # Core business logic, OOP models, validation, security & persistence
├── main_gui.py         # Bilingual Tkinter desktop GUI, custom widgets, KPIs & sortable tables
├── users_db.json       # Auto-generated user credentials and role mappings
├── accounts_db.json    # Auto-generated customer accounts and transaction histories
├── requests_db.json    # Auto-generated transfer request records
└── README.md           # Project documentation
