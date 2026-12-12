# -*- coding: utf-8 -*-
"""Bank logic | منطق نظام البنك: العملاء، الحسابات (OOP)، المستخدمون والصلاحيات، طلبات التحويل، الحفظ والتصدير."""

import csv
import hashlib
import hmac
import json
import math
import os
import random
import re
import shutil
import time
from abc import ABC, abstractmethod
from datetime import datetime

ROLE_ADMIN = "admin"
ROLE_USER = "user"
MIN_OPENING_BALANCE = 5000
MAX_AMOUNT = 1_000_000_000_000
ACCOUNT_TYPES = ("Saving", "Checking")
ALLOWED_DOMAINS = ("gmail.com", "gmail.org", "org.com", "yahoo.com", "outlook.com", "hotmail.com")
REQ_PENDING, REQ_APPROVED, REQ_REJECTED = "Pending", "Approved", "Rejected"
MAX_PENDING_PER_USER = 5
MAX_LOGIN_ATTEMPTS, LOCK_SECONDS = 5, 60
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")

# ---- النص ثنائي اللغة: الإنجليزي على الشمال والعربي على اليمين ----
LRM, RLM = "\u200e", "\u200f"
SEP = f"{LRM}  |  {RLM}"


def bi(en, ar):
    """English (left) | العربية (right)"""
    return f"{en}{SEP}{ar}{RLM}"


DENIED = bi("You don't have permission for this action", "ليس لديك صلاحية لتنفيذ هذه العملية")
M_AMOUNT = bi("Enter a numeric amount greater than zero", "أدخل مبلغاً رقمياً أكبر من الصفر")
M_NO_ACCOUNT = bi("Account not found", "الحساب غير موجود")
M_NO_CHANGE = bi("Nothing was changed", "لم يتم تعديل أي بيانات")
M_FROZEN_WITHDRAW = bi("Account is frozen: withdrawal not allowed. Attempt logged", "الحساب مجمد: السحب غير مسموح. تم تسجيل المحاولة")
M_FROZEN_DEPOSIT = bi("Account is frozen: deposit not allowed. Attempt logged", "الحساب مجمد: الإيداع غير مسموح. تم تسجيل المحاولة")
M_FROZEN_EDIT = bi("Account is frozen: no changes allowed", "الحساب مجمد: لا يمكن إجراء أي تعديل")
M_FROZEN_TRANSFER = bi("Account is frozen: transfer not allowed. Attempt logged", "الحساب مجمد: التحويل غير مسموح. تم تسجيل المحاولة")


# ============================ أدوات مساعدة ============================
def normalize_digits(value):
    """تحويل الأرقام العربية إلى إنجليزية وإزالة المسافات الزائدة"""
    return str(value if value is not None else "").translate(_ARABIC_DIGITS).strip()


def parse_amount(value):
    """إرجاع مبلغ موجب صالح (بخانتين عشريتين) أو None. يرفض nan و inf"""
    try:
        amount = float(normalize_digits(value))
    except ValueError:
        return None
    if not math.isfinite(amount) or amount > MAX_AMOUNT:
        return None
    amount = round(amount, 2)
    return amount if amount > 0 else None


def validate_contact(phone, email):
    phone = normalize_digits(phone)
    email = str(email or "").strip()
    if not re.fullmatch(r"01[0-9]{9}", phone):
        return False, bi("Phone must be 11 digits and start with 01", "رقم التليفون يجب أن يتكون من 11 رقماً ويبدأ بـ 01")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", email):
        return False, bi("Invalid email format. Example: name@gmail.com", "صيغة الإيميل غير صحيحة! مثال: name@gmail.com")
    if email.split("@")[1].lower() not in ALLOWED_DOMAINS:
        domains = " , ".join(ALLOWED_DOMAINS)
        return False, bi("Email domain not allowed. Allowed: " + domains, "نطاق الإيميل غير مسموح. المسموح: " + domains)
    return True, ""


def validate_customer_data(name, n_id, phone, email):
    """التحقق من صحة بيانات العميل قبل الإضافة أو التعديل"""
    name = str(name or "").strip()
    if len(name) < 3 or name.isdigit():
        return False, bi("Enter a valid customer name (at least 3 characters)", "من فضلك أدخل اسم عميل صحيح (3 حروف على الأقل)")
    if not re.fullmatch(r"[0-9]{14}", normalize_digits(n_id)):
        return False, bi("National ID must be exactly 14 digits", "الرقم القومي يجب أن يتكون من 14 رقماً بالضبط")
    return validate_contact(phone, email)


def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000)
    return f"pbkdf2${salt}${digest.hex()}"


def verify_password(password, stored):
    try:
        _, salt, _ = stored.split("$")
        return hmac.compare_digest(hash_password(password, salt), stored)
    except (ValueError, AttributeError):
        return False


def _excel_safe(value):
    """حماية خلايا CSV: منع تنفيذ الصيغ، والحفاظ على الأصفار والأرقام الطويلة"""
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    if re.fullmatch(r"[0-9]{10,}", text):
        return f'="{text}"'
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def _amount_to_number(text):
    """تحويل '+500.00 $' المحفوظة في السجل إلى رقم 500.0 ليقبله Excel"""
    try:
        return float(str(text).replace("$", "").replace(",", "").strip())
    except ValueError:
        return ""


def _csv_text(text):
    """في ملفات CSV نزيل علامات الاتجاه الخفية"""
    return str(text).replace(LRM, "").replace(RLM, "")


def _write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow([_excel_safe(_csv_text(v) if isinstance(v, str) else v) for v in row])


def _write_json(path, data):
    """كتابة آمنة: ملف مؤقت ثم استبدال، حتى لا يتلف الملف لو توقف البرنامج"""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    os.replace(tmp, path)


# ============================ العميل والمستخدم ============================
class Customer:
    def __init__(self, name, c_id, n_id, phone, email):
        self.customer_name = name
        self.customer_id = c_id
        self.customer_national_id = n_id
        self.customer_phone = phone
        self.customer_email = email

    def update_info(self, new_name=None, new_phone=None, new_email=None):
        if new_name:
            self.customer_name = new_name
        if new_phone:
            self.customer_phone = new_phone
        if new_email:
            self.customer_email = new_email

    def show_customer_info(self):
        line = "-" * 30
        print(f"{line}\nCustomer {self.customer_name} Info:\n{line}")
        print(f"Name        : {self.customer_name}")
        print(f"Customer ID : {self.customer_id}")
        print(f"Phone       : {self.customer_phone}\n{line}")


class User:
    """مستخدم النظام ودوره، ورقم العميل المرتبط به (لليوزر العادي)"""

    def __init__(self, username, password_hash, role=ROLE_USER, customer_id=None, full_name=""):
        self.username = username
        self.password_hash = password_hash
        self.role = role if role in (ROLE_ADMIN, ROLE_USER) else ROLE_USER
        self.customer_id = customer_id
        self.full_name = full_name or ""

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def display_name(self):
        return self.full_name or self.username

    def to_dict(self):
        return {"password": self.password_hash, "role": self.role,
                "customer_id": self.customer_id, "full_name": self.full_name}


# ============================ الحسابات (OOP) ============================
class Account():
    TYPE_NAME = ""

    def __init__(self, acc_num, cstmr, balance, frozen=False):
        self.account_number = str(acc_num)
        self.customer = cstmr
        self.__account_balance = round(float(balance), 2)   # Encapsulation
        self.is_frozen = bool(frozen)
        self.transactions = []
        self._save_callback = None
        if balance > 0:
            self.add_transaction(bi("Opening balance", "رصيد افتتاحي"), f"+{balance:.2f} $",
                                 bi("Account opened", "فتح الحساب"))

    def _trigger_save(self):
        if self._save_callback:
            self._save_callback()

    def add_transaction(self, trans_type, amount_str, details):
        self.transactions.insert(0, {
            "time": datetime.now().strftime("%Y-%m-%d  %I:%M %p"),
            "type": trans_type,
            "amount": amount_str,
            "details": details,
        })

    def _set_balance(self, new_balance):
        """للاستخدام داخل كلاسات الحساب فقط"""
        self.__account_balance = round(float(new_balance), 2)

    def get_balance(self):
        return self.__account_balance

    def deposit(self, amount, log=True):
        amount = parse_amount(amount)
        if amount is None or self.reject_if_frozen("deposit", "إيداع", amount):
            return False
        self._set_balance(self.get_balance() + amount)
        if log:
            self.add_transaction(bi("Deposit", "إيداع"), f"+{amount:.2f} $",
                                 bi("Cash deposit into the account", "إيداع نقدي في الحساب"))
            self._trigger_save()
        return True

    def reject_if_frozen(self, operation_en, operation_ar, amount):
        """يمنع أي عملية على حساب مجمد ويسجل المحاولة"""
        if not self.is_frozen:
            return False
        self.add_transaction(bi("Blocked attempt", "محاولة مرفوضة"), "---",
                             bi(f"Attempted {operation_en} of {amount} $ while frozen",
                                f"محاولة {operation_ar} بمبلغ {amount} $ أثناء تجميد الحساب"))
        self._trigger_save()
        return True

    def _debit(self, amount, log):
        self._set_balance(self.get_balance() - amount)
        if log:
            self.add_transaction(bi("Withdraw", "سحب"), f"-{amount:.2f} $",
                                 bi("Cash withdrawal from the account", "سحب نقدي من الحساب"))
            self._trigger_save()

    @abstractmethod
    def available_to_withdraw(self):
        """أقصى مبلغ يمكن سحبه"""

    @abstractmethod
    def apply_monthly_update(self):
        pass

    @abstractmethod
    def terms(self):
        """أسطر وصف مميزات الحساب"""

    @abstractmethod
    def extra_data(self):
        """الإعدادات الخاصة بالنوع (للحفظ)"""

    def withdraw(self, amount, log=True):
        amount = parse_amount(amount)
        if amount is None or self.reject_if_frozen("withdrawal", "سحب", amount):
            return False
        if amount > self.available_to_withdraw():
            return False
        self._debit(amount, log)
        return True


class SavingAccount(Account):
    TYPE_NAME = "Saving"

    def __init__(self, acc_num, cstmr, balance, interest_rate=0.05, min_balance=500, frozen=False):
        super().__init__(acc_num, cstmr, balance, frozen)
        self.interest_rate = interest_rate
        self.min_balance = min_balance

    def available_to_withdraw(self):
        return max(0.0, round(self.get_balance() - self.min_balance, 2))

    def apply_monthly_update(self):
        interest = round(max(self.get_balance(), 0) * self.interest_rate, 2)
        if interest <= 0:
            return
        self._set_balance(self.get_balance() + interest)
        rate = f"{self.interest_rate * 100:g}%"
        self.add_transaction(bi("Monthly interest", "فائدة شهرية"), f"+{interest:.2f} $",
                             bi(f"Interest added ({rate})", f"إضافة فائدة ({rate})"))
        self._trigger_save()

    def terms(self):
        return [bi("Account type: Saving", "نوع الحساب: توفير"),
                bi(f"• Monthly interest: {self.interest_rate * 100:g}%", f"• الفائدة الشهرية: {self.interest_rate * 100:g}%"),
                bi(f"• Minimum balance: {self.min_balance:,.2f} $", f"• الحد الأدنى للرصيد: {self.min_balance:,.2f} $")]

    def extra_data(self):
        return {"interest_rate": self.interest_rate, "min_balance": self.min_balance}


class CheckingAccount(Account):
    TYPE_NAME = "Checking"

    def __init__(self, acc_num, cstmr, balance, overdraft_limit=1000, monthly_fee=50, frozen=False):
        super().__init__(acc_num, cstmr, balance, frozen)
        self.overdraft_limit = overdraft_limit
        self.monthly_fee = monthly_fee

    def available_to_withdraw(self):
        return max(0.0, round(self.get_balance() + self.overdraft_limit, 2))

    def apply_monthly_update(self):
        self._set_balance(self.get_balance() - self.monthly_fee)
        self.add_transaction(bi("Monthly fee", "رسوم شهرية"), f"-{self.monthly_fee:.2f} $",
                             bi("Monthly administrative fee", "خصم الرسوم الإدارية الشهرية"))
        self._trigger_save()

    def terms(self):
        return [bi("Account type: Checking", "نوع الحساب: جاري"),
                bi(f"• Overdraft limit: {self.overdraft_limit:,.2f} $", f"• حد السحب على المكشوف: {self.overdraft_limit:,.2f} $"),
                bi(f"• Monthly fee: {self.monthly_fee:,.2f} $", f"• الرسوم الشهرية: {self.monthly_fee:,.2f} $")]

    def extra_data(self):
        return {"overdraft_limit": self.overdraft_limit, "monthly_fee": self.monthly_fee}


CheakingAccount = CheckingAccount   # للتوافق مع الاسم القديم


# ============================ البنك ============================
class Bank:
    def __init__(self, bank_name, users_file="users_db.json", accounts_file="accounts_db.json",
                 requests_file="requests_db.json"):
        self.bank_name = bank_name
        self.users_file = users_file
        self.accounts_file = accounts_file
        self.requests_file = requests_file
        self.load_warnings = []
        self.login_message = None
        self.accounts = {}
        self.users = {}
        self.requests = []
        self._failed_logins = {}     # username -> (محاولات فاشلة, وقت انتهاء القفل)
        self._unloaded = {}          # سجلات تالفة نحتفظ بها كما هي ولا نحذفها
        self._last_customer_no = 0
        self._last_request_no = 0
        self.load_accounts()
        self.load_users()
        self._merge_same_customers()
        self.load_requests()

    # ---------- الملفات ----------
    def _read_json(self, path):
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("unexpected format")
            return data
        except (ValueError, UnicodeDecodeError):
            backup = f"{path}.corrupt-{datetime.now():%Y%m%d-%H%M%S}"
            os.replace(path, backup)
            self.load_warnings.append(bi(f"File {path} is corrupted; a copy was saved as {backup}",
                                         f"الملف {path} تالف، وتم حفظ نسخة منه باسم {backup}"))
            return None

    def load_accounts(self):
        data = self._read_json(self.accounts_file) or {}
        for acc_num, item in data.items():
            try:
                c = item["customer"]
                customer = Customer(c["name"], c["id"], c["national_id"], c["phone"], c["email"])
                cls = SavingAccount if item["type"] == "Saving" else CheckingAccount
                keys = ("interest_rate", "min_balance") if cls is SavingAccount else ("overdraft_limit", "monthly_fee")
                extra = {k: item[k] for k in keys if k in item}
                acc = cls(str(acc_num), customer, float(item["balance"]),
                          frozen=item.get("frozen", False), **extra)
                acc.transactions = item.get("transactions", [])
                acc._save_callback = self.save_accounts
                self.accounts[str(acc_num)] = acc
            except (KeyError, TypeError, ValueError):
                self._unloaded[acc_num] = item
                self.load_warnings.append(bi(f"Could not load account {acc_num} (missing or corrupted data)",
                                             f"تعذر تحميل الحساب {acc_num} (بيانات ناقصة أو تالفة)"))

    def save_accounts(self):
        data = dict(self._unloaded)
        for acc_num, acc in self.accounts.items():
            c = acc.customer
            data[acc_num] = {
                "type": acc.TYPE_NAME,
                "account_number": acc.account_number,
                "balance": acc.get_balance(),
                "frozen": acc.is_frozen,
                "customer": {"name": c.customer_name, "id": c.customer_id,
                             "national_id": c.customer_national_id,
                             "phone": c.customer_phone, "email": c.customer_email},
                "transactions": acc.transactions,
                **acc.extra_data(),
            }
        _write_json(self.accounts_file, data)

    def load_users(self):
        """يدعم الصيغة القديمة {اسم: كلمة مرور} ويحولها تلقائياً"""
        data = self._read_json(self.users_file)
        if data and isinstance(data.get("users"), dict):
            self._last_customer_no = int(data.get("last_customer_no", 0))
            for name, u in data["users"].items():
                self.users[name] = User(name, u.get("password", ""), u.get("role", ROLE_USER),
                                        u.get("customer_id"), u.get("full_name", ""))
        elif data:
            for name, password in data.items():
                role = ROLE_ADMIN if name == "Admin" else ROLE_USER
                self.users[name] = User(name, hash_password(str(password)), role)
        else:
            self.users["Mahmoud"] = User("Mahmoud", hash_password("0000"))

        if not any(u.is_admin for u in self.users.values()):
            if "Admin" in self.users:
                self.users["Admin"].role = ROLE_ADMIN
            else:
                self.users["Admin"] = User("Admin", hash_password("1234"), ROLE_ADMIN)
        self._last_customer_no = self._highest_customer_no()
        if os.path.exists(self.accounts_file):
            self._reset_numbering_if_empty()
        self.save_users()

    def _reset_numbering_if_empty(self):
        """لو لم يبق أي حساب: يبدأ الترقيم من C1 ويُفك ربط كل المستخدمين
        حتى لا يرى يوزر قديم حساب عميل جديد أخذ نفس الرقم"""
        if self.accounts or self._unloaded:
            return
        self._last_customer_no = 0
        for user in self.users.values():
            user.customer_id = None

    def save_users(self):
        _write_json(self.users_file, {
            "version": 2,
            "last_customer_no": self._last_customer_no,
            "users": {name: u.to_dict() for name, u in self.users.items()},
        })

    def load_requests(self):
        data = self._read_json(self.requests_file) or {}
        items = data.get("requests", [])
        self.requests = [r for r in items if isinstance(r, dict) and "id" in r] if isinstance(items, list) else []
        for r in self.requests:
            for key, default in (("username", ""), ("account", ""), ("to_account", ""), ("customer_name", ""),
                                 ("amount", 0), ("note", ""), ("status", REQ_PENDING), ("created", ""), ("reason", "")):
                r.setdefault(key, default)
        self._last_request_no = max([int(data.get("last_id", 0))] + [int(r["id"]) for r in self.requests])

    def save_requests(self):
        _write_json(self.requests_file, {"last_id": self._last_request_no, "requests": self.requests})

    def backup(self, actor, folder):
        """نسخة احتياطية بتاريخ اليوم من كل ملفات البيانات (أدمن فقط)"""
        if not self._is_admin(actor):
            return False, DENIED
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = os.path.join(folder, f"backup-{stamp}")
        os.makedirs(target, exist_ok=True)
        copied = 0
        for path in (self.accounts_file, self.users_file, self.requests_file):
            if os.path.exists(path):
                shutil.copy2(path, target)
                copied += 1
        return True, bi(f"Backup saved ({copied} files): {target}", f"تم حفظ النسخة الاحتياطية ({copied} ملفات): {target}")

    # ---------- الصلاحيات ----------
    def _resolve(self, actor):
        """نعتمد دائماً على بيانات المستخدم المخزنة وليس على الكائن القادم من الواجهة"""
        return self.users.get(getattr(actor, "username", None))

    def _is_admin(self, actor):
        user = self._resolve(actor)
        return bool(user and user.is_admin)

    def _can_access(self, actor, acc):
        user = self._resolve(actor)
        if not user or not acc:
            return False
        return user.is_admin or (user.customer_id is not None and acc.customer.customer_id == user.customer_id)

    def visible_accounts(self, actor):
        return [a for a in self.accounts.values() if self._can_access(actor, a)]

    def get_account(self, actor, acc_num):
        acc = self.accounts.get(str(acc_num))
        return acc if self._can_access(actor, acc) else None

    # ---------- المستخدمون ----------
    def login(self, username, password):
        """يرجع المستخدم أو None، وتوضع رسالة الخطأ في login_message. القفل المؤقت بعد 5 محاولات فاشلة"""
        self.login_message = None
        username = username.strip()
        key = username.casefold()
        now = time.time()
        _, locked_until = self._failed_logins.get(key, (0, 0))
        if locked_until > now:
            wait = int(locked_until - now) + 1
            self.login_message = bi(f"Too many failed attempts. Try again in {wait} seconds",
                                    f"محاولات فاشلة كثيرة. حاول مرة أخرى بعد {wait} ثانية")
            return None
        user = self.users.get(username) or next(
            (u for n, u in self.users.items() if n.casefold() == username.casefold()), None)
        if user and verify_password(password, user.password_hash):
            self._failed_logins.pop(key, None)
            return user
        count = self._failed_logins.get(key, (0, 0))[0] + 1
        if count >= MAX_LOGIN_ATTEMPTS:
            self._failed_logins[key] = (0, now + LOCK_SECONDS)
        else:
            self._failed_logins[key] = (count, 0)
        self.login_message = bi("Incorrect username or password", "اسم المستخدم أو كلمة المرور غير صحيحة")
        return None

    def register_user(self, username, password, acc_num="", national_id="", full_name=""):
        username, full_name = username.strip(), str(full_name or "").strip()
        if len(username) < 3:
            return False, bi("Username must be at least 3 characters", "اسم المستخدم يجب أن يكون 3 حروف على الأقل")
        if len(password) < 4:
            return False, bi("Password must be at least 4 characters", "كلمة المرور يجب أن تكون 4 خانات على الأقل")
        if username.casefold() in (n.casefold() for n in self.users):
            return False, bi("Username is already taken", "اسم المستخدم مسجل بالفعل")
        customer_id = None
        if acc_num.strip() or national_id.strip():
            ok, result = self._verify_ownership(acc_num, national_id)
            if not ok:
                return False, result
            customer_id = result
        self._failed_logins.pop(username.casefold(), None)
        self.users[username] = User(username, hash_password(password), ROLE_USER, customer_id, full_name)
        self.save_users()
        return True, bi("User created successfully", "تم إنشاء المستخدم بنجاح")

    def change_password(self, actor, old_password, new_password):
        user = self._resolve(actor)
        if not user:
            return False, DENIED
        if not verify_password(old_password, user.password_hash):
            return False, bi("Current password is incorrect", "كلمة المرور الحالية غير صحيحة")
        if len(new_password) < 4:
            return False, bi("Password must be at least 4 characters", "كلمة المرور يجب أن تكون 4 خانات على الأقل")
        if new_password == old_password:
            return False, bi("New password must be different", "كلمة المرور الجديدة يجب أن تختلف عن القديمة")
        user.password_hash = hash_password(new_password)
        self.save_users()
        return True, bi("Password changed successfully", "تم تغيير كلمة المرور بنجاح")

    def _verify_ownership(self, acc_num, national_id):
        """الربط يتطلب رقم الحساب + الرقم القومي لصاحبه، حتى لا يطلع أحد على حساب غيره"""
        acc = self.accounts.get(normalize_digits(acc_num))
        if not acc or str(acc.customer.customer_national_id) != normalize_digits(national_id):
            return False, bi("Account number or National ID is incorrect", "رقم الحساب أو الرقم القومي غير صحيح")
        cid = acc.customer.customer_id
        if any(u.customer_id == cid for u in self.users.values()):
            return False, bi("This account is already linked to another user. Contact the admin",
                             "هذا الحساب مرتبط بمستخدم آخر بالفعل، راجع الأدمن")
        return True, cid

    def link_own_account(self, actor, acc_num, national_id):
        user = self._resolve(actor)
        if not user or user.is_admin or self.visible_accounts(user):
            return False, DENIED
        ok, result = self._verify_ownership(acc_num, national_id)
        if not ok:
            return False, result
        user.customer_id = result
        self.save_users()
        return True, bi("Your account was linked successfully", "تم ربط حسابك بنجاح")

    def admin_link_user(self, actor, username, acc_num=None):
        """ربط مستخدم بحساب (أو فك الربط إذا كان acc_num = None)"""
        if not self._is_admin(actor):
            return False, DENIED
        user = self.users.get(username)
        if not user or user.is_admin:
            return False, bi("Choose a regular user (USER)", "اختر مستخدماً عادياً (USER)")
        if acc_num is None:
            user.customer_id = None
        else:
            acc = self.accounts.get(str(acc_num))
            if not acc:
                return False, bi("Select an account first", "اختر حساباً أولاً")
            user.customer_id = acc.customer.customer_id
        self.save_users()
        return True, bi("User link updated", "تم تحديث ربط المستخدم")

    def admin_toggle_role(self, actor, username):
        if not self._is_admin(actor):
            return False, DENIED
        user = self.users.get(username)
        if not user:
            return False, bi("User not found", "المستخدم غير موجود")
        if user.username == actor.username:
            return False, bi("You cannot change your own role", "لا يمكنك تغيير دورك بنفسك")
        user.role = ROLE_USER if user.is_admin else ROLE_ADMIN
        user.customer_id = None
        self.save_users()
        return True, bi(f"{username} is now: {user.role.upper()}", f"أصبح دور {username} الآن: {user.role.upper()}")

    # ---------- توليد الأرقام ----------
    def generate_account_number(self):
        """رقم حساب عشوائي من 10 أرقام وغير مكرر"""
        while True:
            acc_num = str(random.randint(1000000000, 9999999999))
            if acc_num not in self.accounts and acc_num not in self._unloaded:
                return acc_num

    def _highest_customer_no(self):
        ids = [a.customer.customer_id for a in self.accounts.values()]
        ids += [u.customer_id for u in self.users.values()]
        numbers = [int(m.group(1)) for i in ids if (m := re.fullmatch(r"[Cc](\d+)", str(i or "").strip()))]
        return max(numbers + [self._last_customer_no])

    def generate_customer_id(self):
        """رقم العميل التالي. لا يعاد استخدام رقم عميل محذوف أبداً"""
        return f"C{self._highest_customer_no() + 1}"

    # ---------- إدارة الحسابات ----------
    def open_account(self, actor, name, n_id, phone, email, balance, acc_type, acc_num=None):
        user = self._resolve(actor)
        if not user:
            return False, DENIED, None
        mine = [] if user.is_admin else self.visible_accounts(user)
        name, n_id, phone, email = str(name).strip(), normalize_digits(n_id), normalize_digits(phone), str(email).strip()
        ok, msg = validate_customer_data(name, n_id, phone, email)
        if not ok:
            return False, msg, None
        if mine and n_id != str(mine[0].customer.customer_national_id):
            return False, bi("Use your own National ID", "استخدم الرقم القومي الخاص بك"), None
        same = next((a for a in self.accounts.values() if str(a.customer.customer_national_id) == n_id), None)
        owner = mine[0] if mine else same       # نفس الرقم القومي = نفس العميل
        if owner and owner.customer.customer_name.strip().casefold() != name.casefold():
            return False, bi("This National ID is registered under a different name",
                             "هذا الرقم القومي مسجل باسم مختلف"), None
        if not user.is_admin and not mine and same:
            return False, bi("This National ID already has an account. Use \"Link existing account\"",
                             "هذا الرقم القومي له حساب بالفعل. استخدم «ربط حساب موجود»"), None
        amount = parse_amount(balance)
        if amount is None or amount < MIN_OPENING_BALANCE:
            return False, bi(f"Opening balance must be {MIN_OPENING_BALANCE} or more",
                             f"الرصيد الافتتاحي يجب أن يكون {MIN_OPENING_BALANCE} أو أكثر"), None
        if acc_type not in ACCOUNT_TYPES:
            return False, bi("Invalid account type", "نوع الحساب غير صحيح"), None

        # اليوزر العادي لا يختار رقم حسابه
        number = normalize_digits(acc_num) if (user.is_admin and acc_num) else self.generate_account_number()
        if not re.fullmatch(r"[0-9]{10}", number):
            return False, bi("Account number must be 10 digits", "رقم الحساب يجب أن يتكون من 10 أرقام"), None
        if number in self.accounts or number in self._unloaded:
            return False, bi(f"Account number {number} already exists", f"رقم الحساب {number} موجود بالفعل"), None

        customer_id = owner.customer.customer_id if owner else self.generate_customer_id()
        customer = Customer(name, customer_id, n_id, phone, email)
        cls = SavingAccount if acc_type == "Saving" else CheckingAccount
        account = cls(number, customer, amount)
        account._save_callback = self.save_accounts
        self.accounts[number] = account
        self.save_accounts()
        self._last_customer_no = self._highest_customer_no()
        if not user.is_admin:
            user.customer_id = customer.customer_id
        self.save_users()
        ar_type = "توفير" if acc_type == "Saving" else "جاري"
        return True, bi(f"{acc_type} account {number} opened", f"تم فتح حساب {ar_type} برقم {number}"), account

    def open_account_with_login(self, actor, name, n_id, phone, email, balance, acc_type, acc_num=None,
                                username="", password=""):
        """الأدمن يفتح حساباً ومعه (اختيارياً) اسم مستخدم وكلمة مرور للعميل"""
        username = str(username).strip()
        if not username and not password:
            return self.open_account(actor, name, n_id, phone, email, balance, acc_type, acc_num)
        if not self._is_admin(actor):
            return False, DENIED, None
        if len(username) < 3:
            return False, bi("Username must be at least 3 characters", "اسم المستخدم يجب أن يكون 3 حروف على الأقل"), None
        if len(password) < 4:
            return False, bi("Password must be at least 4 characters", "كلمة المرور يجب أن تكون 4 خانات على الأقل"), None
        if username.casefold() in (n.casefold() for n in self.users):
            return False, bi("Username is already taken", "اسم المستخدم مسجل بالفعل"), None
        nid = normalize_digits(n_id)
        ids = {a.customer.customer_id for a in self.accounts.values() if str(a.customer.customer_national_id) == nid}
        for user in self.users.values():
            if user.customer_id in ids:
                return False, bi(f"This customer already logs in as: {user.username}. Leave the login fields empty",
                                 f"هذا العميل له مستخدم بالفعل: {user.username}. اترك خانتي الدخول فارغتين"), None
        ok, msg, account = self.open_account(actor, name, n_id, phone, email, balance, acc_type, acc_num)
        if not ok:
            return ok, msg, account
        self._failed_logins.pop(username.casefold(), None)
        self.users[username] = User(username, hash_password(password), ROLE_USER,
                                    account.customer.customer_id, account.customer.customer_name)
        self.save_users()
        number = account.account_number
        return True, bi(f"Account {number} opened. Login username: {username}",
                        f"تم فتح الحساب {number}. اسم المستخدم للدخول: {username}"), account

    def usernames_for(self, actor, acc):
        if not self._is_admin(actor):
            return []
        return [u.username for u in self.users.values() if u.customer_id == acc.customer.customer_id]

    def admin_reset_password(self, actor, username, new_password):
        """لو العميل نسي كلمة المرور: الأدمن يحدد كلمة جديدة"""
        if not self._is_admin(actor):
            return False, DENIED
        user = self.users.get(username)
        if not user:
            return False, bi("User not found", "المستخدم غير موجود")
        if len(new_password) < 4:
            return False, bi("Password must be at least 4 characters", "كلمة المرور يجب أن تكون 4 خانات على الأقل")
        user.password_hash = hash_password(new_password)
        self._failed_logins.pop(username.casefold(), None)
        self.save_users()
        return True, bi(f"New password saved for {username}", f"تم حفظ كلمة المرور الجديدة للمستخدم {username}")

    def open_additional_account(self, actor, acc_type, balance):
        """حساب إضافي لليوزر بنفس بياناته ورقمه القومي"""
        user = self._resolve(actor)
        mine = self.visible_accounts(user) if user and not user.is_admin else []
        if not mine:
            return False, DENIED, None
        c = mine[0].customer
        return self.open_account(user, c.customer_name, c.customer_national_id, c.customer_phone,
                                 c.customer_email, balance, acc_type)

    def _merge_same_customers(self):
        """حسابات قديمة بنفس الاسم والرقم القومي تأخذ رقم عميل واحداً"""
        groups = {}
        for acc in self.accounts.values():
            c = acc.customer
            key = (str(c.customer_national_id), str(c.customer_name).strip().casefold())
            groups.setdefault(key, []).append(acc)
        linked = {u.customer_id for u in self.users.values() if u.customer_id}
        changed = False
        for accounts in groups.values():
            ids = sorted({a.customer.customer_id for a in accounts}, key=lambda i: (len(str(i)), str(i)))
            owners = [i for i in ids if i in linked]
            if len(ids) < 2 or len(owners) > 1:
                continue
            for acc in accounts:
                acc.customer.customer_id = owners[0] if owners else ids[0]
            changed = True
        if changed:
            self.save_accounts()

    def edit_account(self, actor, old_acc_num, new_acc_num, new_name, new_nid, new_phone, new_email, new_type):
        """تعديل كامل (للأدمن فقط) مع تسجيل التغييرات"""
        if not self._is_admin(actor):
            return False, DENIED
        old_key = str(old_acc_num)
        new_key = normalize_digits(new_acc_num)
        acc = self.accounts.get(old_key)
        if not acc:
            return False, M_NO_ACCOUNT
        new_name, new_nid = str(new_name).strip(), normalize_digits(new_nid)
        new_phone, new_email = normalize_digits(new_phone), str(new_email).strip()
        ok, msg = validate_customer_data(new_name, new_nid, new_phone, new_email)
        if not ok:
            return False, msg
        if new_type not in ACCOUNT_TYPES:
            return False, bi("Invalid account type", "نوع الحساب غير صحيح")
        if new_key != old_key:
            if not re.fullmatch(r"[0-9]{10}", new_key):
                return False, bi("Account number must be 10 digits", "رقم الحساب يجب أن يتكون من 10 أرقام")
            if new_key in self.accounts or new_key in self._unloaded:
                return False, bi(f"Account number {new_key} is already in use", f"رقم الحساب {new_key} مستخدم بالفعل")
        if new_type == "Saving" and acc.TYPE_NAME != "Saving" and acc.get_balance() < 500:
            return False, bi("Cannot convert to Saving: balance is below the minimum (500 $)",
                             "لا يمكن التحويل إلى توفير: الرصيد أقل من الحد الأدنى (500 $)")

        c = acc.customer
        siblings = [a for a in self.accounts.values()
                    if a is not acc and a.customer.customer_id == c.customer_id]
        if new_nid != str(c.customer_national_id) and any(
                str(a.customer.customer_national_id) == new_nid and a.customer.customer_id != c.customer_id
                for a in self.accounts.values()):
            return False, bi("This National ID belongs to another customer", "هذا الرقم القومي يخص عميلاً آخر")
        labels = {"name": ("Name", "الاسم"), "nid": ("National ID", "الرقم القومي"), "phone": ("Phone", "الهاتف"),
                  "email": ("Email", "الإيميل"), "num": ("Account No", "رقم الحساب"), "type": ("Type", "نوع الحساب")}
        pairs = (("name", c.customer_name, new_name), ("nid", c.customer_national_id, new_nid),
                 ("phone", c.customer_phone, new_phone), ("email", c.customer_email, new_email),
                 ("num", old_key, new_key), ("type", acc.TYPE_NAME, new_type))
        changes = [bi(f"{labels[k][0]}: ({old}) → ({new})", f"{labels[k][1]}: ({old}) ← ({new})")
                   for k, old, new in pairs if str(old) != str(new)]
        if not changes:
            return False, M_NO_CHANGE

        for customer in [c] + [a.customer for a in siblings]:    # بيانات العميل واحدة في كل حساباته
            customer.update_info(new_name, new_phone, new_email)
            customer.customer_national_id = new_nid
        if new_type != acc.TYPE_NAME:
            cls = SavingAccount if new_type == "Saving" else CheckingAccount
            converted = cls(new_key, c, acc.get_balance(), frozen=acc.is_frozen)
            converted.transactions = list(acc.transactions)
            converted._save_callback = self.save_accounts
            acc = converted

        del self.accounts[old_key]
        acc.account_number = new_key
        self.accounts[new_key] = acc
        if new_key != old_key:
            for req in self.requests:
                for field in ("account", "to_account"):
                    if req["status"] == REQ_PENDING and req.get(field) == old_key:
                        req[field] = new_key
            self.save_requests()
        acc.add_transaction(bi("Data edit", "تعديل بيانات"), "---", " ; ".join(changes))
        self.save_accounts()
        return True, bi("Changes saved and logged", "تم حفظ التعديلات وتسجيلها في السجل")

    def update_contact(self, actor, acc_num, phone, email):
        """تعديل الهاتف والإيميل فقط (لصاحب الحساب أو الأدمن)"""
        acc = self.get_account(actor, acc_num)
        if not acc:
            return False, DENIED
        if acc.is_frozen and not self._is_admin(actor):
            return False, M_FROZEN_EDIT
        phone, email = normalize_digits(phone), str(email).strip()
        ok, msg = validate_contact(phone, email)
        if not ok:
            return False, msg
        if (phone, email) == (acc.customer.customer_phone, acc.customer.customer_email):
            return False, M_NO_CHANGE
        for other in self.accounts.values():
            if other.customer.customer_id == acc.customer.customer_id:
                other.customer.update_info(new_phone=phone, new_email=email)
                if not other.is_frozen:
                    other.add_transaction(bi("Data edit", "تعديل بيانات"), "---",
                                      bi("Contact details updated", "تحديث بيانات التواصل"))
        self.save_accounts()
        return True, bi("Contact details updated", "تم تحديث بيانات التواصل")

    def delete_account(self, actor, acc_num):
        if not self._is_admin(actor):
            return False, DENIED
        if self.accounts.pop(str(acc_num), None) is None:
            return False, M_NO_ACCOUNT
        self.save_accounts()
        for req in self.requests:
            if req["status"] == REQ_PENDING and str(acc_num) in (req["account"], req.get("to_account")):
                req.update(status=REQ_REJECTED, resolved_by=actor.username,
                           resolved_at=datetime.now().strftime("%Y-%m-%d  %I:%M %p"),
                           reason=bi("Account was deleted", "تم حذف الحساب"))
        self.save_requests()
        self._reset_numbering_if_empty()
        self.save_users()
        return True, bi("Account deleted", "تم حذف الحساب")

    def toggle_freeze(self, actor, acc_num):
        if not self._is_admin(actor):
            return False, DENIED
        acc = self.accounts.get(str(acc_num))
        if not acc:
            return False, M_NO_ACCOUNT
        acc.is_frozen = not acc.is_frozen
        if acc.is_frozen:
            kind, word_en, word_ar = bi("Freeze", "تجميد"), "frozen", "تجميد"
        else:
            kind, word_en, word_ar = bi("Unfreeze", "تنشيط"), "activated", "تنشيط"
        acc.add_transaction(kind, "---", bi(f"Account {word_en} by {actor.username}", f"تم {word_ar} الحساب بواسطة {actor.username}"))
        self.save_accounts()
        return True, bi(f"Account {acc.account_number} {word_en}", f"تم {word_ar} الحساب {acc.account_number}")

    def apply_monthly_updates(self, actor):
        if not self._is_admin(actor):
            return False, DENIED
        skipped = 0
        for acc in self.accounts.values():
            if acc.is_frozen:
                skipped += 1
                continue
            acc.apply_monthly_update()      # Polymorphism
        self.save_accounts()
        return True, bi(f"Monthly update done. Frozen accounts skipped: {skipped}",
                        f"تم التحديث الشهري. حسابات مجمدة تم تخطيها: {skipped}")

    # ---------- العمليات المالية ----------
    def deposit(self, actor, acc_num, amount):
        acc = self.get_account(actor, acc_num)
        if not acc:
            return False, DENIED
        if not acc.deposit(amount):
            return False, M_FROZEN_DEPOSIT if acc.is_frozen and parse_amount(amount) else M_AMOUNT
        bal = f"{acc.get_balance():,.2f} $"
        return True, bi(f"Deposit done. Current balance: {bal}", f"تم الإيداع. الرصيد الحالي: {bal}")

    def withdraw(self, actor, acc_num, amount):
        acc = self.get_account(actor, acc_num)
        if not acc:
            return False, DENIED
        value = parse_amount(amount)
        if value is None:
            return False, M_AMOUNT
        if not acc.withdraw(value):
            if acc.is_frozen:
                return False, M_FROZEN_WITHDRAW
            avail = f"{acc.available_to_withdraw():,.2f} $"
            return False, bi(f"Amount exceeds the limit. Available: {avail}", f"المبلغ يتخطى الحد المسموح. المتاح للسحب: {avail}")
        bal = f"{acc.get_balance():,.2f} $"
        return True, bi(f"Withdrawal done. Current balance: {bal}", f"تم السحب. الرصيد الحالي: {bal}")

    def recipient_name(self, to_acc_num):
        """الاسم الأول فقط للمستلم، لتأكيد التحويل دون كشف بياناته"""
        acc = self.accounts.get(normalize_digits(to_acc_num))
        parts = str(acc.customer.customer_name).split() if acc else []
        return parts[0] if parts else None

    def recipient_error(self, from_acc_num, to_acc_num):
        """رسالة الخطأ إذا كان الحساب المستلم غير صالح للتحويل، وإلا None"""
        receiver = self.accounts.get(normalize_digits(to_acc_num))
        if receiver is None:
            return bi("Recipient account does not exist", "رقم الحساب المستلم غير موجود")
        if receiver.account_number == normalize_digits(from_acc_num):
            return bi("Cannot transfer to the same account", "لا يمكن التحويل إلى نفس الحساب")
        if receiver.is_frozen:
            return bi("Recipient account is frozen: transfer refused", "حساب المستلم مجمد: تم رفض التحويل")
        return None

    def transfer(self, actor, from_acc_num, to_acc_num, amount):
        """تحويل مباشر. اليوزر العادي لا يملك هذه الصلاحية، يستخدم طلب التحويل"""
        if not self._is_admin(actor):
            return False, bi("Regular users must submit a transfer request to the admin",
                             "اليوزر العادي يرسل طلب تحويل للأدمن")
        sender = self.get_account(actor, from_acc_num)
        if not sender:
            return False, DENIED
        receiver = self.accounts.get(normalize_digits(to_acc_num))
        value = parse_amount(amount)
        if value is None:
            return False, M_AMOUNT
        if sender.reject_if_frozen("transfer", "تحويل", value):
            return False, M_FROZEN_TRANSFER
        problem = self.recipient_error(sender.account_number, to_acc_num)
        if problem:
            return False, problem
        if not sender.withdraw(value, log=False):
            avail = f"{sender.available_to_withdraw():,.2f} $"
            return False, bi(f"Insufficient balance. Available: {avail}", f"الرصيد لا يكفي. المتاح: {avail}")
        receiver.deposit(value, log=False)
        sender.add_transaction(bi("Transfer sent", "تحويل صادر"), f"-{value:.2f} $",
                               bi(f"Transfer to account {receiver.account_number} ({receiver.customer.customer_name})",
                                  f"تحويل إلى حساب {receiver.account_number} ({receiver.customer.customer_name})"))
        receiver.add_transaction(bi("Transfer received", "تحويل وارد"), f"+{value:.2f} $",
                                 bi(f"Transfer from account {sender.account_number} ({sender.customer.customer_name})",
                                    f"تحويل من حساب {sender.account_number} ({sender.customer.customer_name})"))
        self.save_accounts()
        return True, bi(f"{value:,.2f} $ transferred successfully", f"تم تحويل {value:,.2f} $ بنجاح")

    # ---------- طلبات التحويل ----------
    def request_transfer(self, actor, acc_num, to_acc_num, amount, note=""):
        """اليوزر يحدد المستلم والمبلغ، والأدمن يوافق وينفذ أو يرفض"""
        user = self._resolve(actor)
        acc = self.get_account(actor, acc_num)
        if not user or not acc:
            return False, DENIED
        if user.is_admin:
            return False, bi("Admins transfer directly from the Accounts page", "الأدمن ينفذ التحويل مباشرة من صفحة الحسابات")
        value = parse_amount(amount)
        if value is None:
            return False, M_AMOUNT
        if acc.reject_if_frozen("transfer request", "طلب تحويل", value):
            return False, M_FROZEN_TRANSFER
        to_number = normalize_digits(to_acc_num)
        problem = self.recipient_error(acc.account_number, to_number)
        if problem:
            return False, problem
        if value > acc.available_to_withdraw():
            avail = f"{acc.available_to_withdraw():,.2f} $"
            return False, bi(f"Insufficient balance. Available: {avail}", f"الرصيد لا يكفي. المتاح: {avail}")
        pending = [r for r in self.requests if r["username"] == user.username and r["status"] == REQ_PENDING]
        if len(pending) >= MAX_PENDING_PER_USER:
            return False, bi(f"You already have {MAX_PENDING_PER_USER} pending requests",
                             f"لديك بالفعل {MAX_PENDING_PER_USER} طلبات قيد الانتظار")
        self._last_request_no += 1
        self.requests.append({
            "id": self._last_request_no, "username": user.username, "account": acc.account_number,
            "customer_name": acc.customer.customer_name, "amount": value, "note": str(note or "").strip()[:200],
            "status": REQ_PENDING, "created": datetime.now().strftime("%Y-%m-%d  %I:%M %p"),
            "resolved_at": "", "resolved_by": "", "to_account": to_number, "reason": "",
        })
        acc.add_transaction(bi("Transfer request", "طلب تحويل"), "---",
                            bi(f"Request #{self._last_request_no} for {value:,.2f} $ sent to admin",
                               f"طلب رقم {self._last_request_no} بمبلغ {value:,.2f} $ أُرسل للأدمن"))
        self.save_accounts()
        self.save_requests()
        return True, bi(f"Request #{self._last_request_no} sent to the admin", f"تم إرسال الطلب رقم {self._last_request_no} إلى الأدمن")

    def list_requests(self, actor, status="All"):
        user = self._resolve(actor)
        if not user:
            return []
        items = [r for r in self.requests if user.is_admin or r["username"] == user.username]
        if status in (REQ_PENDING, REQ_APPROVED, REQ_REJECTED):
            items = [r for r in items if r["status"] == status]
        return sorted(items, key=lambda r: r["id"], reverse=True)

    def pending_count(self, actor):
        return len(self.list_requests(actor, REQ_PENDING))

    def _find_request(self, req_id):
        return next((r for r in self.requests if str(r["id"]) == str(req_id)), None)

    def resolve_request(self, actor, req_id, to_acc="", approve=True, reason=""):
        """الأدمن يوافق (ويحدد حساب المستلم) أو يرفض"""
        if not self._is_admin(actor):
            return False, DENIED
        req = self._find_request(req_id)
        if not req or req["status"] != REQ_PENDING:
            return False, bi("Request not found or already processed", "الطلب غير موجود أو تمت معالجته")
        now = datetime.now().strftime("%Y-%m-%d  %I:%M %p")
        if approve:
            # المستلم الذي حدده اليوزر لا يتغير. الطلبات القديمة بدون مستلم يحدده الأدمن
            target = req.get("to_account") or normalize_digits(to_acc)
            owner = self.users.get(req["username"])
            if not owner or not self.get_account(owner, req["account"]):
                return False, bi("This user no longer owns the account. Reject the request",
                                 "المستخدم لم يعد صاحب هذا الحساب. ارفض الطلب")
            ok, msg = self.transfer(actor, req["account"], target, req["amount"])
            if not ok:
                return False, msg
            req.update(status=REQ_APPROVED, to_account=target)
        else:
            req.update(status=REQ_REJECTED, reason=str(reason or "").strip()[:200])
            acc = self.accounts.get(req["account"])
            if acc:
                acc.add_transaction(bi("Request rejected", "رفض طلب تحويل"), "---",
                                    bi(f"Request #{req['id']} rejected. {req['reason']}".strip(),
                                       f"تم رفض الطلب رقم {req['id']}. {req['reason']}".strip()))
                self.save_accounts()
        req.update(resolved_at=now, resolved_by=actor.username)
        self.save_requests()
        if approve:
            return True, bi(f"Request #{req['id']} approved and transferred", f"تمت الموافقة على الطلب رقم {req['id']} وتنفيذ التحويل")
        return True, bi(f"Request #{req['id']} rejected", f"تم رفض الطلب رقم {req['id']}")

    def cancel_request(self, actor, req_id):
        user = self._resolve(actor)
        req = self._find_request(req_id)
        if not user or not req or (req["username"] != user.username and not user.is_admin):
            return False, DENIED
        if req["status"] != REQ_PENDING:
            return False, bi("Only pending requests can be cancelled", "يمكن إلغاء الطلبات قيد الانتظار فقط")
        self.requests.remove(req)
        self.save_requests()
        return True, bi(f"Request #{req['id']} cancelled", f"تم إلغاء الطلب رقم {req['id']}")

    # ---------- البحث والتقارير والتصدير ----------
    def search_accounts(self, actor, keyword="", filter_by="All"):
        key = normalize_digits(keyword).casefold()
        results = []
        for acc in self.visible_accounts(actor):
            if key and key not in acc.customer.customer_name.casefold() and key not in acc.account_number:
                continue
            if filter_by in ACCOUNT_TYPES and acc.TYPE_NAME != filter_by:
                continue
            if filter_by == "Frozen" and not acc.is_frozen:
                continue
            results.append(acc)
        return results

    def get_statistics(self, actor):
        if not self._is_admin(actor):
            return None
        accs = list(self.accounts.values())
        total = sum(a.get_balance() for a in accs)
        frozen = sum(a.is_frozen for a in accs)
        saving = sum(a.TYPE_NAME == "Saving" for a in accs)
        return {
            "total_balance": total, "count": len(accs),
            "saving": saving, "checking": len(accs) - saving,
            "active": len(accs) - frozen, "frozen": frozen,
            "average": total / len(accs) if accs else 0,
            "top": max(accs, key=lambda a: a.get_balance()) if accs else None,
            "pending_requests": self.pending_count(actor),
        }

    _TX_HEADER = ["Account No | رقم الحساب", "Customer | اسم العميل", "Date & Time | التاريخ والوقت",
                  "Type | نوع العملية", "Amount ($) | المبلغ", "Details | التفاصيل"]

    def export_history(self, actor, acc_num, path):
        acc = self.get_account(actor, acc_num)
        if not acc:
            return False, DENIED
        rows = [(acc.account_number, acc.customer.customer_name, t.get("time", ""), t.get("type", ""),
                 _amount_to_number(t.get("amount", "")), t.get("details", "")) for t in acc.transactions]
        _write_csv(path, self._TX_HEADER, rows)
        return True, bi("Account statement exported", "تم تصدير كشف الحساب")

    def export_accounts(self, actor, path):
        if not self._is_admin(actor):
            return False, DENIED
        rows = [(a.account_number, a.customer.customer_id, a.customer.customer_name,
                 a.customer.customer_national_id, a.customer.customer_phone, a.customer.customer_email,
                 a.TYPE_NAME, "Frozen | مجمد" if a.is_frozen else "Active | نشط", a.get_balance())
                for a in self.accounts.values()]
        _write_csv(path, ["Account No | رقم الحساب", "Customer ID | رقم العميل", "Name | الاسم",
                          "National ID | الرقم القومي", "Phone | التليفون", "Email | الإيميل",
                          "Type | النوع", "Status | الحالة", "Balance ($) | الرصيد"], rows)
        return True, bi("Accounts report exported", "تم تصدير تقرير الحسابات")

    def export_all_transactions(self, actor, path):
        if not self._is_admin(actor):
            return False, DENIED
        rows = [(a.account_number, a.customer.customer_name, t.get("time", ""), t.get("type", ""),
                 _amount_to_number(t.get("amount", "")), t.get("details", ""))
                for a in self.accounts.values() for t in a.transactions]
        _write_csv(path, self._TX_HEADER, rows)
        return True, bi("All transactions exported", "تم تصدير كل المعاملات")
