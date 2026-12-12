# -*- coding: utf-8 -*-
"""Bank UI | واجهة نظام البنك (Tkinter) - تعتمد الصلاحيات على bank_logic
كل النصوص ثنائية اللغة: الإنجليزي على الشمال والعربي على اليمين."""

import math
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from bank_logic import (Bank, MIN_OPENING_BALANCE, bi, SEP, RLM,
                        REQ_PENDING, REQ_APPROVED, REQ_REJECTED)

# ============================ Design System ============================
COLORS = {
    "navy": "#0B1120", "navy_2": "#111827", "navy_3": "#1F2937",
    "bg": "#F8FAFC", "card": "#FFFFFF", "border": "#E2E8F0",
    "text": "#0F172A", "muted": "#64748B", "light_muted": "#94A3B8", "white": "#FFFFFF",
    "primary": "#2563EB", "primary_h": "#1D4ED8",
    "success": "#059669", "success_h": "#047857",
    "warning": "#D97706", "warning_h": "#B45309",
    "purple": "#7C3AED", "purple_h": "#6D28D9",
    "danger": "#DC2626", "danger_h": "#B91C1C",
    "neutral": "#E2E8F0", "neutral_h": "#CBD5E1",
    "readonly": "#EEF2F7", "zebra": "#F1F5F9",
    "frozen": "#FEE2E2", "frozen_alt": "#FECACA", "frozen_text": "#991B1B",
}
FONT = "Segoe UI"

# ---- تسميات ثنائية اللغة للقوائم (القيمة الداخلية بالإنجليزي) ----
TYPE_LABELS = {"Saving": bi("Saving", "توفير"), "Checking": bi("Checking", "جاري")}
TYPE_FROM = {v: k for k, v in TYPE_LABELS.items()}
FILTER_LABELS = {"All": bi("All", "الكل"), "Saving": TYPE_LABELS["Saving"],
                 "Checking": TYPE_LABELS["Checking"], "Frozen": bi("Frozen", "مجمد")}
FILTER_FROM = {v: k for k, v in FILTER_LABELS.items()}
REQ_LABELS = {"All": bi("All", "الكل"), REQ_PENDING: bi("Pending", "قيد الانتظار"),
              REQ_APPROVED: bi("Approved", "تمت الموافقة"), REQ_REJECTED: bi("Rejected", "مرفوض")}
REQ_FROM = {v: k for k, v in REQ_LABELS.items()}


def font(size=10, bold=False):
    return (FONT, size, "bold") if bold else (FONT, size)


def rtl(text):
    """النص الثنائي اللغة (bi) جاهز. أي سطر عربي فقط نلفه بعلامة RLM لمنع انقلاب الأقواس والرموز"""
    return "\n".join(line if SEP in line else f"{RLM}{line}{RLM}" for line in str(text).split("\n"))


def money(value):
    return f"‎{value:,.2f} $‎"


def info(msg, parent=None):
    messagebox.showinfo(bi("Success", "نجاح"), rtl(msg), parent=parent)


def error(msg, parent=None):
    messagebox.showerror(bi("Alert", "تنبيه"), rtl(msg), parent=parent)


# ============================ مكونات قابلة لإعادة الاستخدام ============================
def make_button(parent, text, command, color="primary", width=13, size=9, pady=6):
    """width=None يجعل الزر بحجم النص"""
    bg = COLORS[color]
    hover = COLORS[color + "_h"]
    fg = COLORS["text"] if color == "neutral" else COLORS["white"]
    size_opt = {} if width is None else {"width": width}
    btn = tk.Button(parent, text=text, command=command, font=font(size, True), bg=bg, fg=fg,
                    activebackground=hover, activeforeground=fg, bd=0, relief="flat",
                    cursor="hand2", pady=pady, padx=10, **size_opt)
    btn.bind("<Enter>", lambda _e: btn.config(bg=hover))
    btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
    return btn


def make_card(parent, **kwargs):
    options = {"bg": COLORS["card"], "highlightthickness": 1,
               "highlightbackground": COLORS["border"], "highlightcolor": COLORS["border"]}
    options.update(kwargs)
    return tk.Frame(parent, **options)


def make_label(parent, text, size=10, bold=False, color="text", bg="card", **kwargs):
    kwargs.setdefault("wraplength", 0)
    return tk.Label(parent, text=rtl(text), font=font(size, bold),
                    fg=COLORS[color], bg=COLORS.get(bg, bg), **kwargs)


class FieldEntry(tk.Entry):
    """خانة إدخال بنص توضيحي وتمييز عند التركيز"""

    def __init__(self, parent, placeholder="", show="", width=26):
        super().__init__(parent, width=width, font=font(10), relief="flat", bd=0,
                         highlightthickness=2, highlightbackground=COLORS["border"],
                         highlightcolor=COLORS["primary"], bg=COLORS["bg"], fg=COLORS["text"],
                         insertbackground=COLORS["text"], readonlybackground=COLORS["readonly"])
        self.placeholder = placeholder
        self.secret = show
        self.showing_placeholder = False
        self.config(show=show)
        self.bind("<FocusIn>", self._focus_in)
        self.bind("<FocusOut>", self._focus_out)
        self._show_placeholder()

    def _show_placeholder(self):
        if self.placeholder and not self.get() and str(self.cget("state")) == "normal":
            self.showing_placeholder = True
            self.config(show="", fg=COLORS["light_muted"], justify="right")
            self.insert(0, self.placeholder)

    def _clear_placeholder(self):
        if self.showing_placeholder:
            self.delete(0, tk.END)
            self.showing_placeholder = False
        self.config(show=self.secret, fg=COLORS["text"], justify="left")

    def _focus_in(self, _event):
        if str(self.cget("state")) == "normal":
            self._clear_placeholder()
            self.config(bg=COLORS["card"])

    def _focus_out(self, _event):
        if str(self.cget("state")) == "normal":
            self.config(bg=COLORS["bg"])
            self._show_placeholder()

    def value(self):
        return "" if self.showing_placeholder else self.get().strip()

    def set(self, value="", readonly=False):
        self.config(state="normal")
        self._clear_placeholder()
        self.delete(0, tk.END)
        self.insert(0, str(value))
        if readonly:
            self.config(state="readonly")
        elif not str(value) and self.focus_get() is not self:
            self._show_placeholder()

    def toggle_secret(self):
        self.secret = "" if self.secret else "•"
        if not self.showing_placeholder:
            self.config(show=self.secret)
        return not self.secret


def password_field(parent):
    """خانة كلمة مرور مع زر إظهار/إخفاء"""
    row = tk.Frame(parent, bg=COLORS["card"])
    entry = FieldEntry(row, show="•", width=25)
    entry.pack(side=tk.LEFT, ipady=6, fill=tk.X, expand=True)

    def toggle():
        btn.config(text=bi("Hide", "إخفاء") if entry.toggle_secret() else bi("Show", "إظهار"))

    btn = make_button(row, bi("Show", "إظهار"), toggle, "neutral", None, 8, 4)
    btn.pack(side=tk.LEFT, padx=(6, 0))
    return row, entry


class ScrollFrame(tk.Frame):
    """إطار قابل للتمرير رأسياً (للشاشات الصغيرة)"""

    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, width=1, height=1)
        bar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.body = tk.Frame(self.canvas, bg=bg)
        window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda _e: self.canvas.config(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(window, width=e.width))
        self.canvas.config(yscrollcommand=bar.set)
        bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)
        self.bind("<Destroy>", self._unbind_wheel)

    def _bind_wheel(self, _event):
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind_all(seq, self._on_wheel)

    def _unbind_wheel(self, _event):
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(seq)

    def _on_wheel(self, event):
        if self.body.winfo_reqheight() > self.canvas.winfo_height():
            up = event.num == 4 or event.delta > 0
            self.canvas.yview_scroll(-2 if up else 2, "units")


class KpiCard(tk.Frame):
    def __init__(self, parent, title, accent):
        super().__init__(parent, bg=COLORS["card"], highlightthickness=1,
                         highlightbackground=COLORS["border"])
        tk.Frame(self, bg=COLORS[accent], width=5).pack(side=tk.RIGHT, fill=tk.Y)
        make_label(self, title, 9, True, "muted").pack(anchor="e", padx=14, pady=(8, 0))
        self.value = make_label(self, "—", 16, True)
        self.value.pack(anchor="e", padx=14, pady=(0, 8))

    def set(self, text):
        self.value.config(text=rtl(text), font=font(16 if len(text) <= 16 else 11, True))


class SortableTree(tk.Frame):
    """جدول بصفوف متبادلة الألوان وترتيب عند الضغط على عنوان العمود"""

    def __init__(self, parent, columns, height=8):
        """columns: قائمة (المفتاح, العنوان, العرض, المحاذاة)"""
        super().__init__(parent, bg=COLORS["card"], highlightthickness=1,
                         highlightbackground=COLORS["border"])
        keys = [c[0] for c in columns]
        self.titles = {c[0]: c[1] for c in columns}
        self.sort_key, self.reverse = None, False
        self.rows = []
        self.tree = ttk.Treeview(self, columns=keys, show="headings", height=height, selectmode="browse")
        for key, title, width, anchor in columns:
            self.tree.heading(key, text=title, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, minwidth=60, anchor=anchor)
        yscroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.config(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        xscroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree.tag_configure("even", background=COLORS["card"])
        self.tree.tag_configure("odd", background=COLORS["zebra"])
        self.tree.tag_configure("frozen_even", background=COLORS["frozen"], foreground=COLORS["frozen_text"])
        self.tree.tag_configure("frozen_odd", background=COLORS["frozen_alt"], foreground=COLORS["frozen_text"])

    def set_rows(self, rows):
        """rows: قائمة قواميس {id, values, sort, frozen}"""
        self.rows = list(rows)
        self._render()

    def sort_by(self, key):
        self.reverse = not self.reverse if self.sort_key == key else False
        self.sort_key = key
        for k, title in self.titles.items():
            arrow = (" ▼" if self.reverse else " ▲") if k == key else ""
            self.tree.heading(k, text=title + arrow)
        self._render()

    def _render(self):
        selected = self.selected()
        self.tree.delete(*self.tree.get_children())
        rows = self.rows
        if self.sort_key:
            rows = sorted(rows, key=lambda r: r["sort"][self.sort_key], reverse=self.reverse)
        for i, row in enumerate(rows):
            tag = ("frozen_" if row.get("frozen") else "") + ("odd" if i % 2 else "even")
            self.tree.insert("", tk.END, iid=row["id"], values=row["values"], tags=(tag,))
        if selected and self.tree.exists(selected):
            self.select(selected)

    def selected(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def select(self, iid):
        if self.tree.exists(iid):
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)


# ============================ التطبيق ============================
class BankApp:
    def __init__(self, root, bank):
        self.root = root
        self.bank = bank
        self.user = None
        self.page = None
        self.btn_requests = None
        self._prefill = None
        root.report_callback_exception = self._show_crash
        root.title(f"{bank.bank_name} - Management System | نظام الإدارة")
        width = min(1320, root.winfo_screenwidth() - 40)
        height = min(820, root.winfo_screenheight() - 80)
        root.geometry(f"{width}x{height}")
        root.minsize(1100, 640)
        root.configure(bg=COLORS["bg"])
        self._setup_style()
        self.show_welcome()
        if bank.load_warnings:
            root.after(200, lambda: error("\n".join(bank.load_warnings)))

    def _show_crash(self, exc_type, exc, tb):
        """أي خطأ غير متوقع يظهر في رسالة بدل أن يختفي في الـ Terminal"""
        details = "".join(traceback.format_exception(exc_type, exc, tb))
        print(details)
        messagebox.showerror("Unexpected error | خطأ غير متوقع", details[-1500:])

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=COLORS["card"], fieldbackground=COLORS["card"],
                        foreground=COLORS["text"], rowheight=30, font=font(10), borderwidth=0)
        style.configure("Treeview.Heading", background=COLORS["navy_2"], foreground=COLORS["white"],
                        font=font(9, True), relief="flat", padding=6)
        style.map("Treeview.Heading", background=[("active", COLORS["navy_3"])])
        style.map("Treeview", background=[("selected", COLORS["primary"])],
                  foreground=[("selected", COLORS["white"])])
        style.configure("TCombobox", fieldbackground=COLORS["bg"], bordercolor=COLORS["border"],
                        arrowcolor=COLORS["text"], padding=5)

    def _new_page(self, bg):
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.unbind(sequence)
        if self.page is not None:
            self.page.destroy()
        self.page = tk.Frame(self.root, bg=bg)
        self.page.pack(fill=tk.BOTH, expand=True)
        return self.page

    # ---------------- شاشات الدخول ----------------
    def show_welcome(self):
        self.user = None
        self.btn_requests = None
        page = self._new_page(COLORS["navy"])
        canvas = tk.Canvas(page, bg=COLORS["navy"], highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        login = make_button(canvas, bi("Log in", "تسجيل الدخول"), self.show_login, "primary", 24, 12, 12)
        signup = make_button(canvas, bi("Create account", "حساب جديد"), self.show_signup, "success", 24, 12, 12)
        canvas.bind("<Configure>", lambda e: self._draw_welcome(canvas, e.width, e.height, login, signup))

    def _draw_background(self, canvas, width, height):
        """تدرج كحلي + عملات وأوراق نقدية وعلامات دولار (مرسومة بالكود)"""
        top, bottom = (8, 14, 30), (21, 40, 82)
        for y in range(0, height, 3):
            color = "#%02x%02x%02x" % tuple(int(a + (b - a) * y / height) for a, b in zip(top, bottom))
            canvas.create_rectangle(0, y, width, y + 3, fill=color, outline=color, tags="bg")

        # أوراق نقدية مائلة
        for fx, fy, angle, scale in ((0.11, 0.17, -18, 1.0), (0.87, 0.27, 16, 1.15), (0.14, 0.73, 14, 1.2),
                                     (0.84, 0.81, -14, 1.0), (0.27, 0.45, -8, 0.7), (0.73, 0.58, 10, 0.7)):
            cx, cy = width * fx, height * fy
            cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))

            def turn(px, py):
                return cx + (px * cos - py * sin) * scale, cy + (px * sin + py * cos) * scale

            for w, h, fill in ((75, 40, "#0F3D38"), (66, 31, "")):
                corners = [turn(px, py) for px, py in ((-w, -h), (w, -h), (w, h), (-w, h))]
                canvas.create_polygon(*[v for point in corners for v in point], fill=fill,
                                      outline="#1F8A70", width=2, tags="bg")
            r = 21 * scale
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#1F8A70", width=2, tags="bg")
            canvas.create_text(cx, cy, text="$", font=font(int(20 * scale), True), fill="#34D399", tags="bg")

        # عملات ذهبية
        for fx, fy, r in ((0.23, 0.09, 24), (0.77, 0.07, 18), (0.05, 0.43, 30), (0.95, 0.51, 34),
                          (0.25, 0.91, 22), (0.69, 0.93, 28), (0.94, 0.09, 26), (0.05, 0.93, 18)):
            cx, cy = width * fx, height * fy
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#3A3018", outline="#B7891E", width=3, tags="bg")
            canvas.create_oval(cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6, outline="#8A6A1C", tags="bg")
            canvas.create_text(cx, cy, text="$", font=font(int(r * 0.7), True), fill="#FBBF24", tags="bg")

        # رموز عملات خافتة
        for fx, fy, symbol, size in ((0.18, 0.30, "€", 34), (0.81, 0.45, "£", 34), (0.09, 0.59, "$", 48),
                                     (0.91, 0.67, "€", 40), (0.33, 0.14, "$", 26), (0.66, 0.17, "¥", 28),
                                     (0.37, 0.93, "£", 24), (0.58, 0.05, "$", 30)):
            canvas.create_text(width * fx, height * fy, text=symbol, font=font(size, True),
                               fill="#24406F", tags="bg")

    def _draw_welcome(self, canvas, width, height, login, signup):
        """يعاد رسم الشاشة مع حجم النافذة"""
        canvas.delete("all")
        self._draw_background(canvas, width, height)

        def rounded(x1, y1, x2, y2, r, **options):
            points = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                      x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1)
            canvas.create_polygon(points, smooth=True, **options)

        def text(x, y, value, size, color, bold=False):
            canvas.create_text(x, y, text=value, font=font(size, bold), fill=color)

        x, y = width / 2, max((height - 560) / 2, 12)
        gold = "#FBBF24"
        rounded(x - 320, y - 6, x + 320, y + 554, 30, fill="#0D1630", outline="#2B4170", width=1)
        # الشعار: مبنى بنك داخل دائرة
        canvas.create_oval(x - 46, y + 18, x + 46, y + 110, fill="#111C3A", outline=gold, width=3)
        canvas.create_polygon(x - 27, y + 53, x, y + 37, x + 27, y + 53, fill=gold)
        for offset in (-20, -8, 5, 17):
            canvas.create_rectangle(x + offset - 1, y + 59, x + offset + 4, y + 80, fill=gold, outline=gold)
        canvas.create_rectangle(x - 27, y + 83, x + 27, y + 90, fill=gold, outline=gold)

        text(x, y + 147, self.bank.bank_name, 36, COLORS["white"], True)
        canvas.create_line(x - 60, y + 183, x + 60, y + 183, fill=gold, width=3)
        text(x, y + 209, "Smart Banking & Accounts Management", 13, "#CBD5E1")
        text(x, y + 235, rtl("نظام البنك الذكي لإدارة الحسابات"), 13, "#CBD5E1")

        features = (("Secure", "دخول آمن", "#38BDF8"), ("Accounts", "توفير وجاري", "#34D399"),
                    ("Transfers", "تحويلات آمنة", "#A78BFA"))
        card_w, gap = 180, 14
        left = x - (3 * card_w + 2 * gap) / 2
        for i, (en, ar, accent) in enumerate(features):
            x1, y1 = left + i * (card_w + gap), y + 266
            rounded(x1, y1, x1 + card_w, y1 + 90, 16, fill="#132043", outline="#2B4170")
            canvas.create_line(x1 + 65, y1 + 16, x1 + card_w - 65, y1 + 16, fill=accent, width=4, capstyle="round")
            text(x1 + card_w / 2, y1 + 41, en, 13, COLORS["white"], True)
            text(x1 + card_w / 2, y1 + 68, rtl(ar), 11, "#94A3B8")

        # الزرين تحت بعض
        canvas.create_window(x, y + 400, window=login, width=340)
        canvas.create_window(x, y + 462, window=signup, width=340)
        text(x, y + 524, f"© {self.bank.bank_name}", 9, "#64748B")

    def _auth_card(self, title, subtitle):
        """كارت في منتصف الشاشة فوق نفس الخلفية"""
        page = self._new_page(COLORS["navy"])
        canvas = tk.Canvas(page, bg=COLORS["navy"], highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        card = make_card(canvas, padx=40, pady=24)
        window = canvas.create_window(0, 0, window=card, anchor="center")

        def center(_event=None):
            width, height = canvas.winfo_width(), canvas.winfo_height()
            total = max(height, card.winfo_reqheight() + 20)     # تمرير لو الشاشة صغيرة
            canvas.delete("bg")
            self._draw_background(canvas, width, total)
            canvas.tag_raise(window)
            canvas.coords(window, width / 2, total / 2)
            canvas.config(scrollregion=(0, 0, width, total))

        def wheel(event):
            if card.winfo_reqheight() + 20 > canvas.winfo_height():
                canvas.yview_scroll(-2 if event.num == 4 or event.delta > 0 else 2, "units")

        canvas.bind("<Configure>", center)
        card.bind("<Configure>", center)
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind(sequence, wheel)
        tk.Label(card, text=f"{self.bank.bank_name} — {title}", font=font(17, True),
                 bg=COLORS["card"], fg=COLORS["text"]).pack()
        make_label(card, subtitle, 10, color="muted").pack(pady=(4, 16))
        return card

    def _auth_label(self, parent, text):
        make_label(parent, text, 10, True).pack(anchor="e", pady=(0, 3))

    def show_login(self):
        card = self._auth_card(bi("Log In", "تسجيل الدخول"),
                               bi("Enter your details to access the system", "أدخل بياناتك للدخول إلى النظام"))
        self._auth_label(card, bi("Username", "اسم المستخدم"))
        username = FieldEntry(card, width=33)
        username.pack(fill=tk.X, ipady=6, pady=(0, 14))
        self._auth_label(card, bi("Password", "كلمة المرور"))
        row, password = password_field(card)
        row.pack(fill=tk.X, pady=(0, 22))

        def submit(_event=None):
            user = self.bank.login(username.value(), password.value())
            if user:
                self.show_app(user)
            else:
                error(self.bank.login_message)

        for entry in (username, password):
            entry.bind("<Return>", submit)
        make_button(card, bi("Log In", "دخول"), submit, "primary", 30, 11, 8).pack(fill=tk.X, pady=(0, 10))
        make_button(card, bi("Back", "رجوع"), self.show_welcome, "neutral", 30, 10).pack(fill=tk.X)
        username.focus_set()

    def show_signup(self):
        card = self._auth_card(bi("Sign Up", "حساب جديد"),
                               bi("Create a new user (USER role)", "أنشئ مستخدماً جديداً (صلاحية USER)"))
        self._auth_label(card, bi("Username", "اسم المستخدم"))
        username = FieldEntry(card, width=33)
        username.pack(fill=tk.X, ipady=6, pady=(0, 10))
        self._auth_label(card, bi("Full name (used as customer name)", "الاسم الكامل (يُستخدم كاسم العميل)"))
        full_name = FieldEntry(card, bi("Optional, defaults to username", "اختياري، الافتراضي اسم المستخدم"), width=33)
        full_name.pack(fill=tk.X, ipady=6, pady=(0, 10))
        passwords = []
        for text in (bi("Password", "كلمة المرور"), bi("Confirm password", "تأكيد كلمة المرور")):
            self._auth_label(card, text)
            row, entry = password_field(card)
            row.pack(fill=tk.X, pady=(0, 10))
            passwords.append(entry)
        tk.Frame(card, bg=COLORS["card"], height=10).pack()

        def submit(_event=None):
            password, confirm = (p.value() for p in passwords)
            if password != confirm:
                return error(bi("Password and confirmation do not match", "كلمة المرور وتأكيدها غير متطابقين"))
            ok, msg = self.bank.register_user(username.value(), password, full_name=full_name.value())
            if not ok:
                return error(msg)
            info(msg)
            self.show_app(self.bank.login(username.value(), password))

        for entry in (username, full_name, *passwords):
            entry.bind("<Return>", submit)
        make_button(card, bi("Sign Up & Enter", "إنشاء ودخول"), submit, "success", 30, 11, 8).pack(fill=tk.X, pady=(0, 10))
        make_button(card, bi("Back", "رجوع"), self.show_welcome, "neutral", 30, 10).pack(fill=tk.X)
        username.focus_set()

    def logout(self):
        if messagebox.askyesno(bi("Logout", "تسجيل الخروج"),
                               rtl(bi("Do you want to log out?", "هل تريد تسجيل الخروج من النظام؟"))):
            self.show_welcome()

    # ---------------- الهيكل الرئيسي ----------------
    def show_app(self, user):
        """تبنى الواجهة حسب الدور: أدوات الأدمن لا تُنشأ أصلاً لليوزر"""
        self.user = user
        page = self._new_page(COLORS["bg"])
        self._build_navbar(page)
        self.content = tk.Frame(page, bg=COLORS["bg"])
        self.content.pack(fill=tk.BOTH, expand=True)
        self.show_accounts_page()

    def _build_navbar(self, page):
        bar = tk.Frame(page, bg=COLORS["navy"])
        bar.pack(fill=tk.X)
        tk.Label(bar, text=self.bank.bank_name, font=font(15, True), bg=COLORS["navy"],
                 fg="#38BDF8").pack(side=tk.RIGHT, padx=18, pady=12)
        badge_color = COLORS["warning"] if self.user.is_admin else COLORS["primary"]
        tk.Label(bar, text=f" {self.user.role.upper()} ", font=font(9, True), bg=badge_color,
                 fg=COLORS["white"], padx=8, pady=3).pack(side=tk.RIGHT, padx=(6, 0))
        tk.Label(bar, text=rtl(self.user.display_name), font=font(11), bg=COLORS["navy"],
                 fg=COLORS["white"]).pack(side=tk.RIGHT, padx=8)
        small = dict(width=None, size=9, pady=5)
        make_button(bar, bi("Logout", "خروج"), self.logout, "danger", **small).pack(side=tk.LEFT, padx=(12, 4), pady=10)
        make_button(bar, bi("Password", "كلمة المرور"), self.show_password_dialog, "neutral", **small).pack(side=tk.LEFT, padx=3)
        bar = tk.Frame(page, bg=COLORS["navy_2"], pady=6)
        bar.pack(fill=tk.X)
        make_button(bar, bi("Accounts", "الحسابات"), self.show_accounts_page, "primary", **small).pack(side=tk.LEFT, padx=3)
        self.btn_requests = make_button(bar, bi("Transfer Requests", "طلبات التحويل"),
                                        self.show_requests_page, "warning", **small)
        self.btn_requests.pack(side=tk.LEFT, padx=3)
        if self.user.is_admin:
            make_button(bar, bi("Reports", "التقارير"), self.show_reports_page, "purple", **small).pack(side=tk.LEFT, padx=3)
            make_button(bar, bi("Users", "المستخدمون"), self.show_users_dialog, "success", **small).pack(side=tk.LEFT, padx=3)
        self._update_badge()

    def _update_badge(self):
        """عدد الطلبات المعلقة على زر الطلبات"""
        if not self.btn_requests or not self.user:
            return
        count = self.bank.pending_count(self.user)
        text = bi("Transfer Requests", "طلبات التحويل") + (f"  ({count})" if count else "")
        try:
            self.btn_requests.config(text=text)
        except tk.TclError:
            self.btn_requests = None

    def _clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def _kpi_row(self, parent, specs):
        row = tk.Frame(parent, bg=COLORS["bg"])
        row.pack(fill=tk.X, padx=12, pady=(12, 0))
        cards = []
        for i, (title, accent) in enumerate(specs):
            card = KpiCard(row, title, accent)
            card.grid(row=0, column=len(specs) - 1 - i, sticky="nsew", padx=4)
            row.grid_columnconfigure(i, weight=1, uniform="kpi")
            cards.append(card)
        return cards

    def _wrap_labels(self, frame, width):
        for child in frame.winfo_children():
            if isinstance(child, tk.Label):
                child.config(wraplength=max(width - 40, 200))

    # ---------------- تغيير كلمة المرور ----------------
    def show_password_dialog(self):
        win = tk.Toplevel(self.root, bg=COLORS["card"])
        win.title(bi("Change Password", "تغيير كلمة المرور"))
        win.geometry("400x400")
        win.transient(self.root)
        fields = []
        for text in (bi("Current password", "كلمة المرور الحالية"), bi("New password", "كلمة المرور الجديدة"),
                     bi("Confirm new password", "تأكيد كلمة المرور الجديدة")):
            make_label(win, text, 10, True).pack(anchor="e", padx=24, pady=(14, 3))
            row, entry = password_field(win)
            row.pack(fill=tk.X, padx=24)
            fields.append(entry)

        def submit(_event=None):
            old, new, confirm = (f.value() for f in fields)
            if new != confirm:
                return error(bi("Password and confirmation do not match", "كلمة المرور وتأكيدها غير متطابقين"), win)
            ok, msg = self.bank.change_password(self.user, old, new)
            if not ok:
                return error(msg, win)
            info(msg, win)
            win.destroy()

        fields[-1].bind("<Return>", submit)
        make_button(win, bi("Save", "حفظ"), submit, "primary", 30, 11, 8).pack(pady=22)
        win.wait_visibility()
        win.grab_set()
        fields[0].focus_set()

    # ---------------- صفحة الحسابات ----------------
    def show_accounts_page(self):
        self._clear_content()
        if self.user.is_admin:
            specs = [(bi("Total liquidity", "إجمالي السيولة"), "primary"), (bi("Accounts", "عدد الحسابات"), "purple"),
                     (bi("Active accounts", "الحسابات النشطة"), "success"), (bi("Frozen accounts", "الحسابات المجمدة"), "danger")]
        else:
            specs = [(bi("My balance", "رصيدي الحالي"), "primary"), (bi("Available to withdraw", "المتاح للسحب"), "success"),
                     (bi("Account status", "حالة الحساب"), "warning"), (bi("Transactions", "عدد العمليات"), "purple")]
        self.kpis = self._kpi_row(self.content, specs)

        paned = tk.PanedWindow(self.content, orient=tk.HORIZONTAL, bg=COLORS["bg"], sashwidth=8, bd=0)
        paned.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        form_card = make_card(paned)
        right = tk.Frame(paned, bg=COLORS["bg"])
        paned.add(form_card, minsize=400, width=420, stretch="never")
        paned.add(right, minsize=650, stretch="always")

        scroll = ScrollFrame(form_card, COLORS["card"])
        scroll.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        scroll.canvas.bind("<Configure>", lambda e: self._wrap_labels(scroll.body, e.width), add="+")
        self.form = scroll.body
        self._build_right_side(right)
        self._build_form()
        self.refresh()

    def _build_right_side(self, right):
        filters = make_card(right, padx=10, pady=8)
        filters.pack(fill=tk.X, pady=(0, 8))
        make_label(filters, bi("Search", "بحث") + ":", 10, True).pack(side=tk.RIGHT)
        self.entry_search = FieldEntry(filters, bi("Name or account no", "بالاسم أو رقم الحساب"), width=20)
        self.entry_search.pack(side=tk.RIGHT, padx=8, ipady=3)
        make_label(filters, bi("View", "عرض") + ":", 10, True).pack(side=tk.RIGHT, padx=(10, 6))
        self.combo_filter = ttk.Combobox(filters, values=list(FILTER_LABELS.values()),
                                         state="readonly", width=14, font=font(9))
        self.combo_filter.set(FILTER_LABELS["All"])
        self.combo_filter.pack(side=tk.RIGHT)
        self.combo_filter.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        self.entry_search.bind("<Return>", lambda _e: self.refresh())
        make_button(filters, bi("Search", "بحث"), self.refresh, "primary", None, 9, 4).pack(side=tk.LEFT, padx=(0, 6))
        make_button(filters, bi("Show All", "عرض الكل"), self.reset_filters, "neutral", None, 9, 4).pack(side=tk.LEFT)

        paned = tk.PanedWindow(right, orient=tk.VERTICAL, bg=COLORS["bg"], sashwidth=8, bd=0)
        paned.pack(fill=tk.BOTH, expand=True)
        top = tk.Frame(paned, bg=COLORS["bg"])
        bottom = make_card(paned, padx=8, pady=6)
        paned.add(top, minsize=290, height=350, stretch="always")
        paned.add(bottom, minsize=130, stretch="always")

        self._build_operations(top)     # تُحزم أولاً لتبقى ظاهرة دائماً
        self.table = SortableTree(top, [
            ("number", bi("Account No", "رقم الحساب"), 170, "center"),
            ("cid", bi("Customer ID", "رقم العميل"), 150, "center"),
            ("name", bi("Customer Name", "اسم العميل"), 170, "center"),
            ("phone", bi("Phone", "التليفون"), 120, "center"),
            ("email", bi("Email", "الإيميل"), 190, "center"),
            ("type", bi("Type", "النوع"), 140, "center"),
            ("status", bi("Status", "الحالة"), 130, "center"),
            ("balance", bi("Balance ($)", "الرصيد"), 150, "center")])
        self.table.pack(fill=tk.BOTH, expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", lambda _e: self.on_select())

        head = tk.Frame(bottom, bg=COLORS["card"])
        head.pack(fill=tk.X, pady=(0, 6))
        self.lbl_history = make_label(head, bi("Account transactions", "سجل معاملات الحساب"), 10, True)
        self.lbl_history.pack(side=tk.RIGHT)
        make_button(head, bi("Export CSV", "تصدير CSV"), self.export_history, "success", None, 9, 3).pack(side=tk.LEFT)
        self.history = SortableTree(bottom, [
            ("time", bi("Date & Time", "التاريخ والوقت"), 190, "center"),
            ("type", bi("Type", "نوع العملية"), 230, "center"),
            ("amount", bi("Amount", "المبلغ"), 130, "center"),
            ("details", bi("Details", "التفاصيل"), 560, "e")], height=5)
        self.history.pack(fill=tk.BOTH, expand=True)

    def _build_operations(self, parent):
        is_admin = self.user.is_admin
        card = make_card(parent, padx=10, pady=8)
        card.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        inputs = tk.Frame(card, bg=COLORS["card"])
        inputs.pack(fill=tk.X)
        make_label(inputs, bi("Amount", "المبلغ") + ":", 9, True).pack(side=tk.RIGHT)
        self.entry_amount = FieldEntry(inputs, width=14)
        self.entry_amount.pack(side=tk.RIGHT, padx=6, ipady=4)
        self.entry_to = None
        for value in (500, 1000, 5000):
            make_button(inputs, f"+{value}", lambda v=value: self.entry_amount.set(v),
                        "neutral", 6, pady=3).pack(side=tk.LEFT, padx=2)

        actions = tk.Frame(card, bg=COLORS["card"])
        actions.pack(fill=tk.X, pady=(8, 0))
        buttons = [(bi("Deposit (+)", "إيداع"), self.deposit, "success"),
                   (bi("Withdraw (-)", "سحب"), self.withdraw, "warning")]
        if is_admin:
            buttons += [(bi("Transfer", "تحويل"), self.transfer, "purple"),
                        (bi("Freeze / Unfreeze", "تجميد / تنشيط"), self.toggle_freeze, "danger"),
                        (bi("Monthly Update", "تحديث شهري"), self.monthly_update, "primary")]
        else:
            buttons.append((bi("Request Transfer", "طلب تحويل"), self.go_request_transfer, "purple"))
        for i, (text, command, color) in enumerate(buttons):
            make_button(actions, text, command, color, None).grid(row=i // 3, column=i % 3, padx=3, pady=3, sticky="ew")
        for col in range(3):
            actions.grid_columnconfigure(col, weight=1, uniform="ops")
        if is_admin:     # خانة الحساب المستلم بجانب أزرار الأدمن
            cell = tk.Frame(actions, bg=COLORS["card"])
            cell.grid(row=1, column=2, padx=3, pady=3, sticky="ew")
            make_label(cell, "إلى حساب", 9, True).pack(side=tk.RIGHT)
            self.entry_to = FieldEntry(cell, "To account", width=12)
            self.entry_to.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), ipady=4)

    # ---------------- النموذج الجانبي ----------------
    def _field(self, key, label, placeholder=""):
        make_label(self.form, label, 9, True).pack(anchor="e", padx=14, pady=(3, 1))
        entry = FieldEntry(self.form, placeholder)
        entry.pack(fill=tk.X, padx=14, ipady=2)
        self.fields[key] = entry
        return entry

    def _type_field(self):
        make_label(self.form, bi("Account Type", "نوع الحساب"), 9, True).pack(anchor="e", padx=14, pady=(6, 2))
        self.combo_type = ttk.Combobox(self.form, values=list(TYPE_LABELS.values()), state="readonly", font=font(10))
        self.combo_type.set(TYPE_LABELS["Saving"])
        self.combo_type.pack(fill=tk.X, padx=14)

    def _type_value(self):
        return TYPE_FROM.get(self.combo_type.get(), "Saving") if self.combo_type else "Saving"

    def _buttons(self, specs):
        row = tk.Frame(self.form, bg=COLORS["card"])
        row.pack(fill=tk.X, padx=10, pady=(8, 2))
        for i, (text, command, color) in enumerate(specs):
            button = make_button(row, text, command, color, None, 8, 4)
            button.config(padx=2)
            button.grid(row=i, column=0, padx=4, pady=3, sticky="ew")
        row.grid_columnconfigure(0, weight=1)

    def _build_form(self):
        for child in self.form.winfo_children():
            child.destroy()
        self.fields, self.combo_type, self.lbl_terms = {}, None, None
        has_account = bool(self.bank.visible_accounts(self.user))
        is_admin = self.user.is_admin
        opening = is_admin or not has_account
        if is_admin:
            title = bi("Customer & account details", "بيانات العميل والحساب")
        elif opening:
            title = bi("Open your first account", "افتح حسابك الأول")
        else:
            title = bi("My details", "بياناتي")
        make_label(self.form, title, 13, True).pack(anchor="e", padx=14, pady=(12, 2))

        if opening:
            if is_admin:
                self._field("number", bi("Account No", "رقم الحساب"))
                self._field("cid", bi("Customer ID", "رقم العميل"))
            self._field("name", bi("Name", "اسم العميل"), bi("e.g. Ahmed Mohamed Ali", "مثال: أحمد محمد علي"))
            self._field("nid", bi("National ID", "الرقم القومي"), bi("14 digits", "14 رقم"))
            self._field("phone", bi("Phone", "التليفون"), bi("11 digits starting with 01", "11 رقم يبدأ بـ 01"))
            self._field("email", bi("Email", "الإيميل"), "name@gmail.com")
            self._field("balance", bi("Opening balance", "الرصيد الافتتاحي"),
                        bi(f"{MIN_OPENING_BALANCE} or more", f"{MIN_OPENING_BALANCE} أو أكثر"))
            self._type_field()
            if is_admin:
                make_label(self.form, bi("Customer login (optional)", "دخول العميل (اختياري)"), 11, True).pack(
                    anchor="e", padx=14, pady=(12, 0))
                self._field("login_user", bi("Username", "اسم المستخدم"), bi("3+ letters", "3 حروف أو أكثر"))
                self._field("login_pass", bi("Password", "كلمة المرور"), bi("4+ characters", "4 خانات أو أكثر"))
        else:
            for key, label in (("name", bi("Name", "الاسم")), ("nid", bi("National ID", "الرقم القومي")),
                               ("phone", bi("Phone (editable)", "التليفون (قابل للتعديل)")),
                               ("email", bi("Email (editable)", "الإيميل (قابل للتعديل)"))):
                self._field(key, label)

        if is_admin:
            self._buttons([(bi("Add Account", "إضافة حساب"), self.add_account, "success"),
                           (bi("Edit Customer", "تعديل العميل"), self.edit_account, "primary"),
                           (bi("Delete Account", "حذف الحساب"), self.delete_account, "danger"),
                           (bi("Clear Fields", "مسح الحقول"), self.clear_form, "neutral")])
        elif opening:
            self._buttons([(bi("Open Account", "فتح حساب"), self.add_account, "success"),
                           (bi("Clear Fields", "مسح الحقول"), self.clear_form, "neutral")])
            make_label(self.form, bi("Already have an account? Link it here", "لديك حساب بالفعل؟ اربطه هنا"),
                       11, True).pack(anchor="e", padx=14, pady=(16, 0))
            self._field("link_number", bi("Account No", "رقم الحساب"))
            self._field("link_nid", bi("National ID", "الرقم القومي"))
            self._buttons([(bi("Link Existing Account", "ربط حساب موجود"), self.link_account, "primary")])
        else:
            self._buttons([(bi("Save Contact Info", "حفظ بيانات التواصل"), self.save_contact, "primary")])
            make_label(self.form, bi("Open another account", "فتح حساب آخر"), 11, True).pack(anchor="e", padx=14, pady=(16, 0))
            make_label(self.form, bi("Account Type", "نوع الحساب"), 9, True).pack(anchor="e", padx=14, pady=(3, 1))
            self.combo_new = ttk.Combobox(self.form, values=list(TYPE_LABELS.values()), state="readonly", font=font(10))
            self.combo_new.set(TYPE_LABELS["Checking"])
            self.combo_new.pack(fill=tk.X, padx=14)
            self._field("new_balance", bi("Opening balance", "الرصيد الافتتاحي"),
                        bi(f"{MIN_OPENING_BALANCE} or more", f"{MIN_OPENING_BALANCE} أو أكثر"))
            self._buttons([(bi("Open New Account", "فتح الحساب الجديد"), self.add_another_account, "success")])

        self.lbl_terms = make_label(self.form, bi("Select an account to see its terms", "اختر حساباً من الجدول لعرض مميزاته"),
                                    9, color="muted", bg="zebra", justify="right", anchor="e", padx=10, pady=10)
        self.lbl_terms.pack(fill=tk.X, padx=14, pady=(10, 14))
        if opening:
            self.clear_form()

    def clear_form(self):
        for entry in self.fields.values():
            entry.set("")
        if "number" in self.fields:
            self.fields["number"].set(self.bank.generate_account_number())
            self.fields["cid"].set(self.bank.generate_customer_id(), readonly=True)
        if "balance" in self.fields:
            self.fields["balance"].set("")
        if not self.user.is_admin and "name" in self.fields:
            self.fields["name"].set(self.user.display_name)      # الاسم من التسجيل يظهر تلقائياً
        if self.combo_type:
            self.combo_type.set(TYPE_LABELS["Saving"])
        table = self.table.tree
        table.selection_remove(*table.selection())
        self._show_account(None)

    def _value(self, key):
        return self.fields[key].value() if key in self.fields else ""

    # ---------------- العرض والتحديث ----------------
    def refresh(self, select=None):
        accounts = self.bank.search_accounts(self.user, self.entry_search.value(),
                                             FILTER_FROM.get(self.combo_filter.get(), "All"))
        rows = []
        for a in accounts:
            c = a.customer
            status = bi("Frozen", "مجمد") if a.is_frozen else bi("Active", "نشط")
            values = (a.account_number, c.customer_id, c.customer_name, c.customer_phone,
                      c.customer_email, TYPE_LABELS[a.TYPE_NAME], status, f"{a.get_balance():,.2f}")
            digits = "".join(ch for ch in str(c.customer_id) if ch.isdigit())
            sort = {"number": a.account_number, "cid": int(digits or 0), "name": c.customer_name.casefold(),
                    "phone": str(c.customer_phone), "email": str(c.customer_email).casefold(),
                    "type": a.TYPE_NAME, "status": a.is_frozen, "balance": a.get_balance()}
            rows.append({"id": a.account_number, "values": values, "sort": sort, "frozen": a.is_frozen})
        target = select or self.table.selected()
        self.table.set_rows(rows)
        if not target and not self.user.is_admin and rows:
            target = rows[0]["id"]          # اليوزر: حدد حسابه تلقائياً
        if target and self.table.tree.exists(target):
            self.table.select(target)
            self.on_select()
        else:
            self._show_account(None)
        self._update_kpis()
        self._update_badge()

    def reset_filters(self):
        self.entry_search.set("")
        self.combo_filter.set(FILTER_LABELS["All"])
        self.refresh()

    def _update_kpis(self):
        if self.user.is_admin:
            s = self.bank.get_statistics(self.user)
            values = [money(s["total_balance"]), s["count"], s["active"], s["frozen"]]
        else:
            accs = self.bank.visible_accounts(self.user)
            if not accs:
                values = ["—", "—", bi("No account", "لا يوجد حساب"), 0]
            else:
                frozen = sum(a.is_frozen for a in accs)
                if not frozen:
                    status = bi("Active", "نشط")
                elif frozen == len(accs):
                    status = bi("Frozen", "مجمد")
                else:
                    status = bi(f"{frozen} of {len(accs)} frozen", f"{frozen} مجمد")
                values = [money(sum(a.get_balance() for a in accs)),
                          money(sum(0 if a.is_frozen else a.available_to_withdraw() for a in accs)),
                          status, sum(len(a.transactions) for a in accs)]
        for card, value in zip(self.kpis, values):
            card.set(str(value))

    def selected_account(self, silent=False):
        acc = self.bank.get_account(self.user, self.table.selected())
        if not acc and not silent:
            error(bi("Select an account from the table first", "اختر حساباً من الجدول أولاً"))
        return acc

    def on_select(self):
        acc = self.selected_account(silent=True)
        if not acc:
            return
        c = acc.customer
        values = {"name": c.customer_name, "nid": c.customer_national_id,
                  "phone": c.customer_phone, "email": c.customer_email}
        if self.user.is_admin:
            values.update(number=acc.account_number, cid=c.customer_id, balance=f"{acc.get_balance():.2f}")
        readonly = {"cid", "balance"} if self.user.is_admin else {"name", "nid"}
        for key, value in values.items():
            if key in self.fields:
                self.fields[key].set(value, readonly=key in readonly)
        for key in ("login_user", "login_pass"):
            if key in self.fields:
                self.fields[key].set("")
        if self.combo_type:
            self.combo_type.set(TYPE_LABELS[acc.TYPE_NAME])
        self._show_account(acc)

    def _show_account(self, acc):
        """تحديث المميزات وسجل المعاملات"""
        if acc is None:
            self.lbl_history.config(text=rtl(bi("Account transactions (select an account)", "سجل معاملات الحساب (اختر حساباً من الجدول)")))
            self.history.set_rows([])
            if self.lbl_terms:
                self.lbl_terms.config(text=rtl(bi("Select an account to see its terms", "اختر حساباً من الجدول لعرض مميزاته")),
                                      fg=COLORS["muted"])
            return
        lines = acc.terms() + ([bi("⛔ Account frozen: all operations stopped",
                                   "⛔ الحساب مجمد: كل العمليات متوقفة")] if acc.is_frozen else [])
        if self.user.is_admin:
            names = ", ".join(self.bank.usernames_for(self.user, acc))
            lines = lines + [bi(f"Login user: {names or 'none'}", f"مستخدم الدخول: {names or 'لا يوجد'}")]
        if self.lbl_terms:
            self.lbl_terms.config(text=rtl("\n".join(lines)),
                                  fg=COLORS["danger"] if acc.is_frozen else COLORS["text"])
        self.lbl_history.config(text=rtl(bi(f"Transactions: {acc.account_number}", "سجل المعاملات")))
        rows = []
        for i, t in enumerate(acc.transactions):
            text = str(t.get("amount", ""))
            try:
                number = float(text.replace("$", "").strip())
            except ValueError:
                number = 0.0
            # السجل محفوظ من الأحدث للأقدم؛ الترتيب بالوقت يعتمد على الموضع
            rows.append({"id": str(i),
                         "values": (t.get("time", ""), rtl(t.get("type", "")), f"‎{text}", rtl(t.get("details", ""))),
                         "sort": {"time": -i, "type": str(t.get("type", "")), "amount": number,
                                  "details": str(t.get("details", ""))}})
        self.history.tree.selection_remove(*self.history.tree.selection())
        self.history.set_rows(rows)

    def _finish(self, result, select=None, clear_amount=False):
        """عرض نتيجة العملية وتحديث الشاشة (حتى عند الرفض ليظهر تسجيل المحاولة)"""
        ok, msg = result[0], result[1]
        if ok and clear_amount:
            self.entry_amount.set("")
            if self.entry_to:
                self.entry_to.set("")
        self.refresh(select)
        info(msg) if ok else error(msg)

    # ---------------- أحداث الأزرار ----------------
    def add_account(self):
        keys = ("name", "nid", "phone", "email", "balance")
        if not all(self._value(k) for k in keys):
            return error(bi("Please fill in all fields", "من فضلك املأ كل البيانات"))
        ok, msg, account = self.bank.open_account_with_login(
            self.user, *(self._value(k) for k in keys), self._type_value(), self._value("number") or None,
            self._value("login_user"), self._value("login_pass"))
        if not ok:
            return error(msg)
        self.entry_search.set("")
        self.combo_filter.set(FILTER_LABELS["All"])
        if self.user.is_admin:
            self.refresh()
            self.clear_form()
        else:
            self._build_form()
            self.refresh(account.account_number)
        info(msg)

    def add_another_account(self):
        ok, msg, account = self.bank.open_additional_account(
            self.user, TYPE_FROM.get(self.combo_new.get(), "Checking"), self._value("new_balance"))
        if not ok:
            return error(msg)
        self.entry_search.set("")
        self.combo_filter.set(FILTER_LABELS["All"])
        self.fields["new_balance"].set("")
        self.refresh(account.account_number)
        info(msg)

    def edit_account(self):
        acc = self.selected_account()
        if not acc:
            return
        ok, msg = self.bank.edit_account(
            self.user, acc.account_number, self._value("number"), self._value("name"), self._value("nid"),
            self._value("phone"), self._value("email"), self._type_value())
        if not ok:
            return error(msg)
        number = self._value("number")
        self.table.tree.selection_remove(*self.table.tree.selection())
        self._finish((ok, msg), select=number)

    def save_contact(self):
        acc = self.selected_account()
        if acc:
            self._finish(self.bank.update_contact(self.user, acc.account_number,
                                                  self._value("phone"), self._value("email")))

    def link_account(self):
        ok, msg = self.bank.link_own_account(self.user, self._value("link_number"), self._value("link_nid"))
        if not ok:
            return error(msg)
        self._build_form()
        self._finish((ok, msg))

    def delete_account(self):
        acc = self.selected_account()
        if not acc:
            return
        n = acc.account_number
        question = "\n".join([
            bi(f"Delete account {n}?", f"هل أنت متأكد من حذف الحساب رقم {n}؟"),
            bi(f"Current balance: {money(acc.get_balance())}", f"الرصيد الحالي: {money(acc.get_balance())}"),
            bi("This cannot be undone", "لا يمكن التراجع عن الحذف")])
        if messagebox.askyesno(bi("Confirm delete", "تأكيد الحذف"), rtl(question), icon="warning"):
            result = self.bank.delete_account(self.user, n)
            self.refresh()
            self.clear_form()
            info(result[1]) if result[0] else error(result[1])

    def toggle_freeze(self):
        acc = self.selected_account()
        if not acc:
            return
        en, ar = ("activate", "تنشيط") if acc.is_frozen else ("freeze", "تجميد")
        question = bi(f"Do you want to {en} account {acc.account_number}?", f"هل تريد {ar} الحساب {acc.account_number}؟")
        if messagebox.askyesno(bi("Confirm", "تأكيد"), rtl(question)):
            self._finish(self.bank.toggle_freeze(self.user, acc.account_number))

    def monthly_update(self):
        if messagebox.askyesno(bi("Monthly Update", "التحديث الشهري"),
                               rtl(bi("Interest and fees will be applied to all accounts. Continue?",
                                      "سيتم تطبيق الفوائد والرسوم على كل الحسابات. متابعة؟"))):
            self._finish(self.bank.apply_monthly_updates(self.user))

    def deposit(self):
        acc = self.selected_account()
        if acc:
            self._finish(self.bank.deposit(self.user, acc.account_number, self.entry_amount.value()),
                         clear_amount=True)

    def withdraw(self):
        acc = self.selected_account()
        if acc:
            self._finish(self.bank.withdraw(self.user, acc.account_number, self.entry_amount.value()),
                         clear_amount=True)

    def transfer(self):
        """تحويل مباشر (للأدمن فقط)"""
        acc = self.selected_account()
        if not acc:
            return
        to, amount = self.entry_to.value(), self.entry_amount.value()
        name = self.bank.recipient_name(to)
        if name and not acc.is_frozen and not self.bank.recipient_error(acc.account_number, to):
            question = bi(f"Transfer {amount} $ to account {to} ({name})?", f"تحويل {amount} $ إلى حساب {to} ({name})؟")
            if not messagebox.askyesno(bi("Confirm transfer", "تأكيد التحويل"), rtl(question)):
                return
        self._finish(self.bank.transfer(self.user, acc.account_number, to, amount), clear_amount=True)

    def go_request_transfer(self):
        """اليوزر: زر التحويل يفتح صفحة الطلبات التي تصل للأدمن"""
        acc = self.selected_account()
        if not acc:
            return
        self._prefill = {"account": acc.account_number, "amount": self.entry_amount.value()}
        self.show_requests_page()

    # ---------------- طلبات التحويل ----------------
    def show_requests_page(self):
        self._clear_content()
        is_admin = self.user.is_admin
        prefill, self._prefill = self._prefill, None
        self.req_fields = {}

        paned = tk.PanedWindow(self.content, orient=tk.HORIZONTAL, bg=COLORS["bg"], sashwidth=8, bd=0)
        paned.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)
        side = make_card(paned)
        right = tk.Frame(paned, bg=COLORS["bg"])
        paned.add(side, minsize=420, width=450, stretch="never")
        paned.add(right, minsize=600, stretch="always")
        form = ScrollFrame(side, COLORS["card"])
        form.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.req_form = form.body

        form.canvas.bind("<Configure>", lambda e: self._wrap_labels(form.body, e.width), add="+")

        def field(key, label, placeholder=""):
            make_label(self.req_form, label, 9, True).pack(anchor="e", padx=14, pady=(8, 1))
            entry = FieldEntry(self.req_form, placeholder)
            entry.pack(fill=tk.X, padx=14, ipady=3)
            self.req_fields[key] = entry
            return entry

        def buttons(specs):
            for text, command, color in specs:
                make_button(self.req_form, text, command, color, None, 9, 5).pack(fill=tk.X, padx=14, pady=(8, 0))

        if is_admin:
            make_label(self.req_form, bi("Review request", "مراجعة الطلب"), 13, True).pack(anchor="e", padx=14, pady=(12, 2))
            self.lbl_req_info = make_label(self.req_form, bi("Select a request from the table", "اختر طلباً من الجدول"),
                                           9, color="muted", bg="zebra", justify="right", anchor="e", padx=10, pady=10)
            self.lbl_req_info.pack(fill=tk.X, padx=14, pady=(6, 0))
            field("to", bi("Recipient account no", "رقم حساب المستلم"), bi("Account to receive the money", "الحساب الذي سيستلم المبلغ"))
            self.lbl_recipient = make_label(self.req_form, "", 9, True, "primary")
            self.lbl_recipient.pack(anchor="e", padx=14, pady=(3, 0))
            self.req_fields["to"].bind("<KeyRelease>", self._preview_recipient)
            field("reason", bi("Rejection reason (optional)", "سبب الرفض (اختياري)"))
            buttons([(bi("Approve & Transfer", "موافقة وتنفيذ التحويل"), self.approve_request, "success"),
                     (bi("Reject", "رفض الطلب"), self.reject_request, "danger")])
        else:
            make_label(self.req_form, bi("New transfer request", "طلب تحويل جديد"), 13, True).pack(anchor="e", padx=14, pady=(12, 2))
            make_label(self.req_form, bi("Enter the recipient, then the admin reviews and executes it",
                                         "اكتب حساب المستلم، ثم يراجع الأدمن الطلب وينفذه"),
                       9, color="muted", bg="zebra", justify="right", anchor="e", padx=10, pady=10).pack(fill=tk.X, padx=14, pady=(6, 0))
            make_label(self.req_form, bi("From account", "من حساب"), 9, True).pack(anchor="e", padx=14, pady=(8, 1))
            self.req_choices = {f"{a.account_number} — {a.customer.customer_name}": a.account_number
                                for a in self.bank.visible_accounts(self.user)}
            self.combo_req_acc = ttk.Combobox(self.req_form, values=list(self.req_choices), state="readonly", font=font(10))
            self.combo_req_acc.pack(fill=tk.X, padx=14)
            for label, number in self.req_choices.items():
                if not prefill or prefill["account"] == number:
                    self.combo_req_acc.set(label)
                    break
            field("to", bi("Recipient account no", "رقم حساب المستلم"), bi("10 digits", "10 أرقام"))
            self.lbl_recipient = make_label(self.req_form, "", 9, True, "primary")
            self.lbl_recipient.pack(anchor="e", padx=14, pady=(3, 0))
            self.req_fields["to"].bind("<KeyRelease>", self._preview_recipient)
            field("amount", bi("Amount", "المبلغ"))
            if prefill and prefill.get("amount"):
                self.req_fields["amount"].set(prefill["amount"])
            field("note", bi("Note for the admin (optional)", "ملاحظة للأدمن (اختياري)"))
            buttons([(bi("Send Request", "إرسال الطلب"), self.send_request, "success"),
                     (bi("Cancel Selected Request", "إلغاء الطلب المحدد"), self.cancel_request, "neutral")])

        head = make_card(right, padx=10, pady=8)
        head.pack(fill=tk.X, pady=(0, 8))
        title = bi("All transfer requests", "كل طلبات التحويل") if is_admin else bi("My transfer requests", "طلبات التحويل الخاصة بي")
        make_label(head, title, 12, True).pack(side=tk.RIGHT)
        self.combo_req_filter = ttk.Combobox(head, values=list(REQ_LABELS.values()), state="readonly", width=22, font=font(9))
        self.combo_req_filter.set(REQ_LABELS[REQ_PENDING] if is_admin else REQ_LABELS["All"])
        self.combo_req_filter.pack(side=tk.LEFT)
        self.combo_req_filter.bind("<<ComboboxSelected>>", lambda _e: self.refresh_requests())

        self.req_table = SortableTree(right, [
            ("id", bi("No", "رقم"), 100, "center"), ("time", bi("Date & Time", "التاريخ والوقت"), 210, "center"),
            ("user", bi("User", "المستخدم"), 140, "center"), ("account", bi("Account", "الحساب"), 170, "center"),
            ("amount", bi("Amount ($)", "المبلغ"), 180, "center"), ("status", bi("Status", "الحالة"), 220, "center"),
            ("detail", bi("Recipient / Note", "المستلم / ملاحظة"), 300, "e")], height=12)
        self.req_table.pack(fill=tk.BOTH, expand=True)
        self.req_table.tree.bind("<<TreeviewSelect>>", lambda _e: self.on_request_select())
        self.refresh_requests()

    def refresh_requests(self):
        status = REQ_FROM.get(self.combo_req_filter.get(), "All")
        rows = []
        for r in self.bank.list_requests(self.user, status):
            detail = r["reason"] if r["status"] == REQ_REJECTED and r["reason"] else r["note"]
            if r["to_account"]:
                detail = f"→ {r['to_account']}   {detail}".strip()
            values = (r["id"], r["created"], r["username"], r["account"], f"{r['amount']:,.2f}",
                      REQ_LABELS[r["status"]], rtl(detail))
            sort = {"id": r["id"], "time": r["created"], "user": r["username"].casefold(), "account": r["account"],
                    "amount": r["amount"], "status": r["status"], "detail": detail}
            rows.append({"id": str(r["id"]), "values": values, "sort": sort, "frozen": r["status"] == REQ_REJECTED})
        self.req_table.set_rows(rows)
        self._update_badge()
        self.on_request_select()

    def _selected_request(self):
        rid = self.req_table.selected()
        return self.bank._find_request(rid) if rid else None

    def on_request_select(self):
        if not self.user.is_admin:
            return
        req = self._selected_request()
        self.req_fields["to"].set(req["to_account"] if req else "",
                                  readonly=bool(req and req["to_account"]))
        self._preview_recipient()
        if not req:
            self.lbl_req_info.config(text=rtl(bi("Select a request from the table", "اختر طلباً من الجدول")), fg=COLORS["muted"])
            return
        acc = self.bank.accounts.get(req["account"])
        balance = money(acc.get_balance()) if acc else "—"
        lines = [bi(f"Request #{req['id']} — {req['status']}", f"طلب رقم {req['id']} — {REQ_LABELS[req['status']].split(SEP)[-1].strip(RLM)}"),
                 bi(f"Customer: {req['customer_name']}", f"العميل: {req['customer_name']}"),
                 bi(f"From account: {req['account']}", f"من حساب: {req['account']}"),
                 bi(f"Current balance: {balance}", f"الرصيد الحالي: {balance}"),
                 bi(f"Amount: {money(req['amount'])}", f"المبلغ: {money(req['amount'])}")]
        if req["note"]:
            lines.append(bi(f"Note: {req['note']}", f"ملاحظة: {req['note']}"))
        self.lbl_req_info.config(text=rtl("\n".join(lines)), fg=COLORS["text"])

    def _preview_recipient(self, _event=None):
        number = self.req_fields["to"].value()
        name = self.bank.recipient_name(number)
        problem = self.bank.recipient_error("", number) if name else None
        text = problem or (bi(f"Recipient: {name}", f"المستلم: {name}") if name else "")
        self.lbl_recipient.config(text=rtl(text), fg=COLORS["danger" if problem else "primary"])

    def send_request(self):
        number = self.req_choices.get(self.combo_req_acc.get())
        if not number:
            return error(bi("Select an account first", "اختر حساباً أولاً"))
        to = self.req_fields["to"].value()
        if not to:
            return error(bi("Enter the recipient account number", "اكتب رقم حساب المستلم"))
        ok, msg = self.bank.request_transfer(self.user, number, to, self.req_fields["amount"].value(),
                                             self.req_fields["note"].value())
        if ok:
            self.req_fields["to"].set("")
            self.lbl_recipient.config(text="")
            self.req_fields["amount"].set("")
            self.req_fields["note"].set("")
            self.combo_req_filter.set(REQ_LABELS["All"])
        self.refresh_requests()
        info(msg) if ok else error(msg)

    def cancel_request(self):
        rid = self.req_table.selected()
        if not rid:
            return error(bi("Select a request from the table first", "اختر طلباً من الجدول أولاً"))
        ok, msg = self.bank.cancel_request(self.user, rid)
        self.refresh_requests()
        info(msg) if ok else error(msg)

    def approve_request(self):
        req = self._selected_request()
        if not req:
            return error(bi("Select a request from the table first", "اختر طلباً من الجدول أولاً"))
        to = self.req_fields["to"].value()
        problem = self.bank.recipient_error(req["account"], to)
        if problem:
            return error(problem)
        name = self.bank.recipient_name(to)
        question = bi(f"Transfer {req['amount']:,.2f} $ from account {req['account']} to account {to} ({name})?",
                      f"تحويل {req['amount']:,.2f} $ من حساب {req['account']} إلى حساب {to} ({name})؟")
        if not messagebox.askyesno(bi("Confirm transfer", "تأكيد التحويل"), rtl(question)):
            return
        ok, msg = self.bank.resolve_request(self.user, req["id"], to, approve=True)
        self.refresh_requests()
        info(msg) if ok else error(msg)

    def reject_request(self):
        req = self._selected_request()
        if not req:
            return error(bi("Select a request from the table first", "اختر طلباً من الجدول أولاً"))
        if not messagebox.askyesno(bi("Confirm", "تأكيد"),
                                   rtl(bi(f"Reject request #{req['id']}?", f"هل تريد رفض الطلب رقم {req['id']}؟"))):
            return
        ok, msg = self.bank.resolve_request(self.user, req["id"], approve=False, reason=self.req_fields["reason"].value())
        if ok:
            self.req_fields["reason"].set("")
        self.refresh_requests()
        info(msg) if ok else error(msg)

    # ---------------- التصدير ----------------
    def _export(self, default_name, exporter):
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=default_name,
                                            filetypes=[("CSV (Excel)", "*.csv")])
        if not path:
            return
        try:
            ok, msg = exporter(path)
        except OSError as exc:
            return error(bi(f"Could not save the file. Make sure it is not open in Excel.\n{exc}",
                            f"تعذر حفظ الملف. تأكد أنه غير مفتوح في Excel.\n{exc}"))
        info(msg) if ok else error(msg)

    def export_history(self):
        acc = self.selected_account()
        if acc:
            self._export(f"statement_{acc.account_number}.csv",
                         lambda p: self.bank.export_history(self.user, acc.account_number, p))

    def backup_data(self):
        folder = filedialog.askdirectory(title="Choose backup folder | اختر مجلد النسخة الاحتياطية")
        if not folder:
            return
        try:
            ok, msg = self.bank.backup(self.user, folder)
        except OSError as exc:
            return error(bi(f"Backup failed: {exc}", f"فشل النسخ الاحتياطي: {exc}"))
        info(msg) if ok else error(msg)

    # ---------------- التقارير (أدمن) ----------------
    def show_reports_page(self):
        stats = self.bank.get_statistics(self.user)
        if stats is None:
            return error(bi("You don't have permission", "ليس لديك صلاحية"))
        self._clear_content()
        scroll = ScrollFrame(self.content, COLORS["bg"])
        scroll.pack(fill=tk.BOTH, expand=True)
        body = scroll.body
        make_label(body, bi(f"{self.bank.bank_name} Reports", f"لوحة تقارير {self.bank.bank_name}"),
                   18, True, bg="bg").pack(anchor="e", padx=16, pady=(18, 4))

        top = stats["top"]
        top_text = (f"{top.customer.customer_name} — {money(top.get_balance())}" if top
                    else bi("No accounts yet", "لا يوجد حسابات بعد"))
        groups = [
            [(bi("Total liquidity", "إجمالي السيولة"), "primary", money(stats["total_balance"])),
             (bi("Average balance", "متوسط الرصيد"), "purple", money(stats["average"])),
             (bi("Total accounts", "إجمالي عدد الحسابات"), "primary", stats["count"])],
            [(bi("Saving accounts", "حسابات التوفير"), "success", stats["saving"]),
             (bi("Checking accounts", "الحسابات الجارية"), "warning", stats["checking"]),
             (bi("Active accounts", "الحسابات النشطة"), "success", stats["active"]),
             (bi("Frozen accounts", "الحسابات المجمدة"), "danger", stats["frozen"])],
            [(bi("Top customer by balance", "أعلى عميل رصيداً"), "warning", top_text),
             (bi("Pending transfer requests", "طلبات تحويل معلقة"), "purple", stats["pending_requests"])],
        ]
        for group in groups:
            cards = self._kpi_row(body, [(title, color) for title, color, _ in group])
            for card, (_, _, value) in zip(cards, group):
                card.set(str(value))

        row = tk.Frame(body, bg=COLORS["bg"])
        row.pack(anchor="e", padx=12, pady=18)
        make_button(row, bi("Export all accounts (CSV)", "تصدير كل الحسابات (CSV)"), lambda: self._export(
            "accounts_report.csv", lambda p: self.bank.export_accounts(self.user, p)),
            "success", None, 10, 8).pack(side=tk.RIGHT, padx=4)
        make_button(row, bi("Export all transactions (CSV)", "تصدير كل المعاملات (CSV)"), lambda: self._export(
            "all_transactions.csv", lambda p: self.bank.export_all_transactions(self.user, p)),
            "primary", None, 10, 8).pack(side=tk.RIGHT, padx=4)
        make_button(row, bi("Backup data", "نسخة احتياطية"), self.backup_data,
                    "purple", None, 10, 8).pack(side=tk.RIGHT, padx=4)

    # ---------------- إدارة المستخدمين (أدمن) ----------------
    def show_users_dialog(self):
        if not self.user.is_admin:
            return
        self.show_accounts_page()
        selected = {"acc": None}
        win = tk.Toplevel(self.root, bg=COLORS["bg"])
        win.title(bi("Users", "المستخدمون"))
        win.geometry("760x560")
        win.transient(self.root)
        make_label(win, bi("Users & account links", "المستخدمون وربطهم بالحسابات"), 13, True, bg="bg").pack(anchor="e", padx=12, pady=10)

        picker = make_card(win, padx=8, pady=8)
        picker.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=12)
        choices = {f"{a.account_number} — {a.customer.customer_name}": a.account_number
                   for a in self.bank.accounts.values()}
        top_row = tk.Frame(picker, bg=COLORS["card"])
        top_row.pack(fill=tk.X)
        button_row = tk.Frame(picker, bg=COLORS["card"])
        button_row.pack(fill=tk.X, pady=(8, 0))
        make_label(top_row, bi("Account", "الحساب") + ":", 9, True).pack(side=tk.RIGHT, padx=(6, 0))
        combo = ttk.Combobox(top_row, values=list(choices), state="readonly", width=34)
        combo.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        reset_row = tk.Frame(picker, bg=COLORS["card"])
        reset_row.pack(fill=tk.X, pady=(8, 0))
        make_label(reset_row, bi("New password", "كلمة مرور جديدة") + ":", 9, True).pack(side=tk.RIGHT, padx=(6, 0))
        new_password = FieldEntry(reset_row, width=20)
        new_password.pack(side=tk.RIGHT, ipady=3)

        def reset(name):
            result = self.bank.admin_reset_password(self.user, name, new_password.value())
            if result[0]:
                new_password.set("")
            return result

        make_button(reset_row, bi("Reset password", "تغيير كلمة المرور"), lambda: run(reset),
                    "purple", None).pack(side=tk.LEFT, padx=3)

        table = SortableTree(win, [("user", bi("Username", "اسم المستخدم"), 190, "center"),
                                   ("name", bi("Full name", "الاسم"), 190, "center"),
                                   ("role", bi("Role", "الدور"), 100, "center"),
                                   ("cid", bi("Customer ID", "رقم العميل"), 150, "center")])

        def reload():
            table.set_rows([{"id": u.username, "values": (u.username, u.full_name or "—", u.role.upper(), u.customer_id or "—"),
                             "sort": {"user": u.username.casefold(), "name": u.full_name.casefold(),
                                      "role": u.role, "cid": u.customer_id or ""}}
                            for u in self.bank.users.values()])

        def run(action):
            name = table.selected()
            if not name:
                return messagebox.showwarning(bi("Alert", "تنبيه"), rtl(bi("Select a user", "اختر مستخدماً")), parent=win)
            ok, msg = action(name)
            reload()
            (messagebox.showinfo if ok else messagebox.showerror)(bi("Users", "المستخدمون"), rtl(msg), parent=win)

        def link(name):
            selected["acc"] = choices.get(combo.get())
            if not selected["acc"]:
                return False, bi("Select an account from the list", "اختر حساباً من القائمة")
            return self.bank.admin_link_user(self.user, name, selected["acc"])

        for text, command, color in (
                (bi("Link to account", "ربط بالحساب"), lambda: run(link), "primary"),
                (bi("Unlink", "فك الربط"), lambda: run(lambda n: self.bank.admin_link_user(self.user, n)), "neutral"),
                (bi("Change role", "تغيير الدور"), lambda: run(lambda n: self.bank.admin_toggle_role(self.user, n)), "warning")):
            make_button(button_row, text, command, color, None).pack(side=tk.RIGHT, padx=3)
        table.pack(fill=tk.BOTH, expand=True, padx=12)
        reload()
        win.wait_visibility()
        win.grab_set()


def main():
    root = tk.Tk()
    BankApp(root, Bank("Bank"))
    root.mainloop()


if __name__ == "__main__":
    main()
