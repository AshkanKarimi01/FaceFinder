# -*- coding: utf-8 -*-
"""
main.py
برنامه‌ی «جداکننده عکس‌های من» — رابط کاربری گرافیکی

این برنامه به شما کمک می‌کند تا از داخل یک پوشه‌ی بزرگ پر از عکس (مثلاً عکس‌های
دوربین گوشی یا یک مهمانی)، تمام عکس‌هایی که خودِ شما در آن‌ها حضور دارید را
به‌صورت خودکار پیدا کرده و در یک پوشه‌ی جداگانه کپی/منتقل کند.

تمام پردازش‌ها به‌صورت کاملاً محلی روی سیستم خود شما انجام می‌شود و هیچ عکسی
به هیچ سروری ارسال نمی‌گردد.
"""

import os
import sys
import time
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

import installer
import image_utils

APP_TITLE   = "چهره یاب 3000"
APP_VERSION = "1.0.0"

# ══════════════════════════════════════════════════════════════════
#  RTL / BiDi  —  پشتیبانی از راست‌به‌چپ در Tkinter
#
#  Tkinter متن را فقط چپ‌به‌راست رندر می‌کند و هیچ پشتیبانی
#  داخلی از استاندارد Unicode BiDi ندارد. بنابراین کلمات فارسی
#  معکوس دیده می‌شوند.
#
#  راه‌حل استاندارد: تمام متن‌های فارسی را با پایپ‌لاین
#     arabic_reshaper  →  python-bidi  get_display()
#  پیش‌پردازش کنیم. arabic_reshaper شکل اتصال حروف را درست
#  می‌کند و python-bidi ترتیب بصری کاراکترها را برای رندر LTR
#  تنظیم می‌کند؛ نتیجه در Tkinter کاملاً صحیح نمایش داده می‌شود.
#
#  پچ به‌صورت خودکار روی تمام ویجت‌های CTk اعمال می‌شود؛
#  هیچ تغییری در کد رابط کاربری لازم نیست.
# ══════════════════════════════════════════════════════════════════
import unicodedata as _ud


def _bidi(text: str) -> str:
    """
    پیش‌پردازش متن فارسی برای نمایش صحیح در Tkinter.
    اگر کتابخانه‌ها هنوز نصب نشده‌اند (مثلاً اولین اجرا قبل از نصب)،
    متن را بدون تغییر برمی‌گرداند.
    """
    if not text or not isinstance(text, str):
        return text
    # فقط رشته‌هایی که حاوی حروف راست‌به‌چپ هستند پردازش می‌شوند
    if not any(_ud.bidirectional(c) in {'R', 'AL', 'AN'} for c in text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text), base_dir='R')
    except ImportError:
        return text   # کتابخانه هنوز نصب نشده؛ بعد از نصب درست می‌شود
    except Exception:
        return text


def _patch_ctk_for_rtl() -> None:
    """
    تمام ویجت‌های CTk را پچ می‌کند تا آرگومان text به‌صورت خودکار
    از تابع _bidi عبور کند — هم در __init__ و هم در configure().
    """
    def _fix(kwargs: dict) -> dict:
        out = dict(kwargs)
        if isinstance(out.get('text'), str):
            out['text'] = _bidi(out['text'])
        if isinstance(out.get('values'), (list, tuple)):
            out['values'] = [_bidi(v) if isinstance(v, str) else v
                             for v in out['values']]
        return out

    def _make_init(orig):
        def _patched(self, *a, **kw):
            orig(self, *a, **_fix(kw))
        return _patched

    def _make_conf(orig):
        def _patched(self, **kw):
            orig(self, **_fix(kw))
        return _patched

    for _cls in (ctk.CTkLabel, ctk.CTkButton,
                 ctk.CTkCheckBox, ctk.CTkRadioButton, ctk.CTkOptionMenu):
        _cls.__init__ = _make_init(_cls.__init__)
        if hasattr(_cls, 'configure'):
            _cls.configure = _make_conf(_cls.configure)


_patch_ctk_for_rtl()


def _setup_rtl_textbox(textbox) -> None:
    """
    یک CTkTextbox را برای نمایش راست‌به‌چپ آماده می‌کند.
    تگ «rtl» را با راست‌چینی تعریف می‌کند تا هر خط لاگ
    راست‌چین و خوانا باشد.
    """
    try:
        textbox._textbox.tag_configure("rtl", justify="right")
    except Exception:
        pass


def _insert_rtl_log(textbox, text: str) -> None:
    """
    یک خط متن فارسی را با اعمال BiDi و راست‌چینی در textbox درج می‌کند.
    """
    bidi_text = _bidi(text)
    try:
        textbox._textbox.insert("end", bidi_text + "\n", "rtl")
    except Exception:
        textbox.insert("end", bidi_text + "\n")

# ---------------------------------------------------------------------------
# پالت رنگی برنامه (برای ظاهر مدرن‌تر نسبت به تم پیش‌فرض)
# ---------------------------------------------------------------------------
ACCENT = "#6C5CE7"        # بنفش مدرن
ACCENT_HOVER = "#5847d1"
DANGER = "#e74c3c"
SUCCESS = "#2ecc71"
WARNING = "#f1c40f"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ---------------------------------------------------------------------------
# ابزار کمکی: راهنمای کوچک (Tooltip) برای دکمه‌های "؟"
# ---------------------------------------------------------------------------
class InfoTip(ctk.CTkToplevel):
    def __init__(self, parent, text, x, y):
        super().__init__(parent)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.geometry(f"+{x}+{y}")
        frame = ctk.CTkFrame(self, fg_color="#2b2b3b", corner_radius=10, border_width=1,
                              border_color=ACCENT)
        frame.pack()
        label = ctk.CTkLabel(frame, text=text, justify="right", anchor="e",
                              wraplength=320, font=ctk.CTkFont(size=12), text_color="#f0f0f0")
        label.pack(padx=14, pady=10)


def add_help_icon(parent, text, row=None, column=None, **grid_kwargs):
    """یک آیکون ⓘ کوچک می‌سازد که با کلیک، توضیح را نشان می‌دهد."""
    icon = ctk.CTkLabel(parent, text="ⓘ", text_color=ACCENT, font=ctk.CTkFont(size=15, weight="bold"),
                         cursor="hand2")
    tip_holder = {"tip": None}

    def toggle(event=None):
        if tip_holder["tip"] is not None and tip_holder["tip"].winfo_exists():
            tip_holder["tip"].destroy()
            tip_holder["tip"] = None
            return
        x = icon.winfo_rootx() + 10
        y = icon.winfo_rooty() + 20
        tip_holder["tip"] = InfoTip(parent, text, x, y)

    icon.bind("<Button-1>", toggle)
    if row is not None:
        icon.grid(row=row, column=column, **grid_kwargs)
    return icon


# ---------------------------------------------------------------------------
# اجرای کارهای زمان‌بر در یک ترد جدا (بدون قفل شدن رابط کاربری)
# ---------------------------------------------------------------------------
class BackgroundJob:
    def __init__(self, target_fn):
        self.target_fn = target_fn
        self.q = queue.Queue()
        self.thread = None

    def log(self, msg):
        self.q.put(("log", msg))

    def progress(self, value):
        self.q.put(("progress", value))

    def done(self, ok, payload=None):
        self.q.put(("done", (ok, payload)))

    def start(self):
        def runner():
            try:
                self.target_fn(self.log, self.progress, self.done)
            except Exception as e:
                self.log(f"✗ خطای غیرمنتظره: {e}")
                self.done(False, None)
        self.thread = threading.Thread(target=runner, daemon=True)
        self.thread.start()


# ---------------------------------------------------------------------------
# صفحه‌ی ۱: داشبورد
# ---------------------------------------------------------------------------
class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        title = ctk.CTkLabel(self, text="👋 خوش آمدید", font=ctk.CTkFont(size=28, weight="bold"))
        title.pack(anchor="e", padx=30, pady=(30, 5))

        subtitle = ctk.CTkLabel(
            self,
            text="با این برنامه می‌توانید عکس‌های خودتان را از میان انبوهی از عکس‌های دیگران\n"
                 "به‌صورت خودکار و با هوش مصنوعی پیدا کنید — حتی در عکس‌های دسته‌جمعی.",
            font=ctk.CTkFont(size=14), text_color="#aaaaaa", justify="right",
        )
        subtitle.pack(anchor="e", padx=30, pady=(0, 25))

        steps_frame = ctk.CTkFrame(self, fg_color="#1f1f2e", corner_radius=16)
        steps_frame.pack(fill="x", padx=30, pady=10)

        steps = [
            ("۱", "ابتدا به تب «نصب پیش‌نیازها» بروید و دکمه‌ی نصب را بزنید (فقط بار اول لازم است)."),
            ("۲", "به تب «جداسازی عکس‌ها» بروید و چند عکس واضح از چهره‌ی خودتان انتخاب کنید."),
            ("۳", "پوشه‌ی حاوی عکس‌های دسته‌جمعی و پوشه‌ی خروجی را مشخص کنید."),
            ("۴", "روی دکمه‌ی «شروع جستجو» بزنید و نتیجه را در پوشه‌ی خروجی ببینید!"),
        ]
        for num, text in steps:
            row = ctk.CTkFrame(steps_frame, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=12)
            badge = ctk.CTkLabel(row, text=num, width=32, height=32, corner_radius=16,
                                  fg_color=ACCENT, text_color="white",
                                  font=ctk.CTkFont(size=14, weight="bold"))
            badge.pack(side="right", padx=(12, 0))
            lbl = ctk.CTkLabel(row, text=text, font=ctk.CTkFont(size=13), justify="right",
                                anchor="e", wraplength=650)
            lbl.pack(side="right", fill="x", expand=True)

        # کارت وضعیت
        self.status_card = ctk.CTkFrame(self, fg_color="#1f1f2e", corner_radius=16)
        self.status_card.pack(fill="x", padx=30, pady=20)
        ctk.CTkLabel(self.status_card, text="وضعیت سیستم", font=ctk.CTkFont(size=16, weight="bold")
                     ).pack(anchor="e", padx=20, pady=(15, 5))
        self.status_label = ctk.CTkLabel(self.status_card, text="در حال بررسی ...",
                                          font=ctk.CTkFont(size=13), justify="right", anchor="e")
        self.status_label.pack(anchor="e", padx=20, pady=(0, 15))

        privacy = ctk.CTkLabel(
            self,
            text="🔒 حریم خصوصی: تمام پردازش‌ها فقط روی سیستم خودِ شما انجام می‌شود.\n"
                 "هیچ عکسی به هیچ سروری ارسال یا آپلود نمی‌گردد.",
            font=ctk.CTkFont(size=12), text_color="#888888", justify="right",
        )
        privacy.pack(anchor="e", padx=30, pady=(0, 20))

        self.refresh_status()

    def refresh_status(self):
        missing = installer.missing_packages()
        if missing:
            text = f"❌ کتابخانه‌های نصب‌نشده: {', '.join(missing)}\nبرای ادامه، به تب «نصب پیش‌نیازها» بروید."
            color = DANGER
        else:
            text = "✅ همه‌ی پیش‌نیازها نصب شده‌اند. آماده‌ی استفاده هستید!"
            color = SUCCESS
        self.status_label.configure(text=text, text_color=color)


# ---------------------------------------------------------------------------
# صفحه‌ی ۲: نصب پیش‌نیازها
# ---------------------------------------------------------------------------
class InstallPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.job = None

        title = ctk.CTkLabel(self, text="⚙️ نصب پیش‌نیازها", font=ctk.CTkFont(size=24, weight="bold"))
        title.pack(anchor="e", padx=30, pady=(25, 5))

        desc = ctk.CTkLabel(
            self,
            text="با کلیک روی دکمه‌ی زیر، تمام کتابخانه‌های نرم‌افزاری مورد نیاز و مدل‌های\n"
                 "هوش مصنوعی تشخیص چهره به‌صورت خودکار از میرور پرسرعت ایرانی «لیارا»\n"
                 "دانلود و نصب می‌شوند. این کار فقط یک‌بار لازم است و نیاز به دانش فنی ندارد.",
            font=ctk.CTkFont(size=13), text_color="#aaaaaa", justify="right",
        )
        desc.pack(anchor="e", padx=30, pady=(0, 15))

        # لیست پکیج‌ها با وضعیت
        self.pkg_frame = ctk.CTkFrame(self, fg_color="#1f1f2e", corner_radius=16)
        self.pkg_frame.pack(fill="x", padx=30, pady=5)
        self.pkg_labels = {}
        for pkg, _mod in installer.REQUIRED_PACKAGES:
            row = ctk.CTkFrame(self.pkg_frame, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=6)
            # RTL: نام پکیج راست، آیکون وضعیت چپ
            lbl_name = ctk.CTkLabel(row, text=pkg, font=ctk.CTkFont(size=13),
                                     anchor="e", justify="right")
            lbl_name.pack(side="right", fill="x", expand=True)
            lbl_status = ctk.CTkLabel(row, text="؟", width=30, font=ctk.CTkFont(size=14, weight="bold"))
            lbl_status.pack(side="left")
            self.pkg_labels[pkg] = lbl_status

        ai_row = ctk.CTkFrame(self.pkg_frame, fg_color="transparent")
        ai_row.pack(fill="x", padx=20, pady=(6, 14))
        ctk.CTkLabel(ai_row, text="مدل‌های هوش مصنوعی تشخیص چهره (~۳۷ مگابایت)",
                     font=ctk.CTkFont(size=13), anchor="e", justify="right"
                     ).pack(side="right", fill="x", expand=True)
        self.model_status_lbl = ctk.CTkLabel(ai_row, text="؟", width=30, font=ctk.CTkFont(size=14, weight="bold"))
        self.model_status_lbl.pack(side="left")

        # دکمه‌ی نصب — پهنای کامل برای سهولت کلیک
        self.install_btn = ctk.CTkButton(
            self, text="🚀 نصب / بررسی خودکار همه چیز", height=48,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            command=self.start_install,
        )
        self.install_btn.pack(fill="x", padx=30, pady=15)

        self.progress = ctk.CTkProgressBar(self, height=14, progress_color=ACCENT)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=30, pady=(0, 10))

        ctk.CTkLabel(self, text="گزارش زنده عملیات نصب:", font=ctk.CTkFont(size=12), anchor="e"
                     ).pack(anchor="e", padx=30)
        self.log_box = ctk.CTkTextbox(self, height=220, font=ctk.CTkFont(size=12, family="Consolas"))
        self.log_box.pack(fill="both", expand=True, padx=30, pady=(5, 20))
        self.log_box.configure(state="disabled")
        _setup_rtl_textbox(self.log_box)

        note = ctk.CTkLabel(
            self,
            text="ℹ️ نکته: نصب خودِ زبان برنامه‌نویسی پایتون از طریق فایل «Setup_and_Run.bat» و\n"
                 "از سایت رسمی python.org انجام می‌شود (تنها مورد خارج از میرور ایرانی، چون\n"
                 "میرور داخلی برای نصب‌کننده‌ی خودِ پایتون وجود ندارد). تمام کتابخانه‌های بعدی\n"
                 "از میرور لیارا دریافت می‌شوند.",
            font=ctk.CTkFont(size=11), text_color="#777777", justify="right",
        )
        note.pack(anchor="e", padx=30, pady=(0, 20))

        self.refresh_status()

    def append_log(self, text):
        self.log_box.configure(state="normal")
        _insert_rtl_log(self.log_box, text)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def refresh_status(self):
        status = installer.check_all()
        for pkg, ok in status.items():
            lbl = self.pkg_labels[pkg]
            lbl.configure(text="✅" if ok else "❌", text_color=SUCCESS if ok else DANGER)
        # وضعیت مدل‌ها بدون ایمپورت face_engine بررسی می‌شود تا قبل از نصب opencv خطا ندهد
        try:
            import face_engine
            ready = face_engine.models_ready()
        except Exception:
            ready = False
        self.model_status_lbl.configure(text="✅" if ready else "❌",
                                         text_color=SUCCESS if ready else DANGER)

    def start_install(self):
        self.install_btn.configure(state="disabled", text="⏳ در حال نصب ...")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.progress.set(0)

        def task(log, progress, done):
            ok = installer.install_all(log=log, progress=lambda v: progress(v * 0.6))
            if ok:
                try:
                    import face_engine
                    log("\nدر حال بررسی/دانلود مدل‌های هوش مصنوعی ...")
                    face_engine.download_models(log=log, progress=lambda v: progress(0.6 + v * 0.4))
                except Exception as e:
                    log(f"✗ دانلود مدل‌ها ناموفق بود: {e}")
                    ok = False
            done(ok, None)

        self.job = BackgroundJob(task)
        self.job.start()
        self.after(80, self.poll_job)

    def poll_job(self):
        if self.job is None:
            return
        try:
            while True:
                kind, payload = self.job.q.get_nowait()
                if kind == "log":
                    self.append_log(payload)
                elif kind == "progress":
                    self.progress.set(payload)
                elif kind == "done":
                    ok, _ = payload
                    self.install_btn.configure(state="normal", text="🚀 نصب / بررسی خودکار همه چیز")
                    if ok:
                        self.append_log("\n🎉 همه چیز با موفقیت آماده شد! می‌توانید به تب «جداسازی عکس‌ها» بروید.")
                    else:
                        self.append_log("\n⚠ نصب با مشکلی مواجه شد. گزارش بالا را بررسی کنید یا دوباره تلاش کنید.")
                    self.refresh_status()
                    self.app.dashboard.refresh_status()
                    self.job = None
                    return
        except queue.Empty:
            pass
        self.after(80, self.poll_job)


# ---------------------------------------------------------------------------
# صفحه‌ی ۳: تشخیص و جداسازی عکس‌ها
# ---------------------------------------------------------------------------
class SortPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.ref_paths = []
        self.job = None

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=0, pady=0)

        title = ctk.CTkLabel(scroll, text="🔍 جداسازی عکس‌های من", font=ctk.CTkFont(size=24, weight="bold"))
        title.pack(anchor="e", padx=30, pady=(25, 15))

        # --- بخش ۱: عکس‌های مرجع ---
        self._section_header(scroll, "۱) عکس‌(های) مرجع شما",
                              "حداقل یک عکس واضح و تک‌نفره از چهره‌ی خودتان انتخاب کنید. "
                              "هرچه عکس‌های بیشتر و با زاویه‌های متفاوت انتخاب کنید، دقتِ تشخیص بالاتر می‌رود.")
        ref_card = ctk.CTkFrame(scroll, fg_color="#1f1f2e", corner_radius=16)
        ref_card.pack(fill="x", padx=30, pady=5)
        ref_btn_row = ctk.CTkFrame(ref_card, fg_color="transparent")
        ref_btn_row.pack(fill="x", padx=15, pady=15)
        ctk.CTkButton(ref_btn_row, text="➕ انتخاب عکس مرجع", fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      command=self.choose_reference).pack(side="right")
        self.ref_count_lbl = ctk.CTkLabel(ref_btn_row, text="هیچ عکسی انتخاب نشده",
                                           anchor="e", justify="right")
        self.ref_count_lbl.pack(side="right", padx=10)
        self.ref_list_frame = ctk.CTkFrame(ref_card, fg_color="transparent")
        self.ref_list_frame.pack(fill="x", padx=15, pady=(0, 15))

        # --- بخش ۲: پوشه مبدا ---
        self._section_header(scroll, "۲) پوشه‌ی مبدأ (عکس‌های دسته‌جمعی)",
                              "پوشه‌ای که می‌خواهید در آن جستجو شود — مثلاً پوشه‌ی عکس‌های دوربین گوشی یا یک مهمانی.")
        self.source_var = tk.StringVar(value="")
        self._folder_picker_row(scroll, self.source_var, self.choose_source, "انتخاب پوشه‌ی مبدأ")
        self.source_count_lbl = ctk.CTkLabel(scroll, text="", anchor="e", text_color="#888888",
                                              font=ctk.CTkFont(size=12))
        self.source_count_lbl.pack(anchor="e", padx=30)

        self.recursive_var = tk.BooleanVar(value=True)
        rec_row = ctk.CTkFrame(scroll, fg_color="transparent")
        rec_row.pack(fill="x", padx=30, pady=(5, 0))
        ctk.CTkCheckBox(rec_row, text="جستجو در زیرپوشه‌ها هم انجام شود", variable=self.recursive_var,
                        onvalue=True, offvalue=False, command=self.refresh_source_count
                        ).pack(side="right")

        # --- بخش ۳: پوشه مقصد ---
        self._section_header(scroll, "۳) پوشه‌ی مقصد (خروجی)",
                              "عکس‌هایی که خودتان در آن‌ها پیدا شوید، در این پوشه قرار می‌گیرند.")
        self.output_var = tk.StringVar(value="")
        self._folder_picker_row(scroll, self.output_var, self.choose_output, "انتخاب پوشه‌ی مقصد")

        # --- بخش ۴: تنظیمات پیشرفته ---
        self._section_header(scroll, "۴) تنظیمات", "")

        settings_card = ctk.CTkFrame(scroll, fg_color="#1f1f2e", corner_radius=16)
        settings_card.pack(fill="x", padx=30, pady=5)

        # حساسیت تشخیص
        sens_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        sens_row.pack(fill="x", padx=20, pady=(18, 5))
        ctk.CTkLabel(sens_row, text="دقتِ تطبیق چهره", font=ctk.CTkFont(size=13, weight="bold")
                     ).pack(side="right")
        add_help_icon(sens_row, "مقدار کم‌تر: عکس‌های بیشتری پیدا می‌شوند ولی احتمال اشتباه (تشخیص یک "
                                 "فرد دیگر به‌جای شما) کمی بیشتر می‌شود.\n"
                                 "مقدار بیشتر: تشخیص دقیق‌تر و سخت‌گیرانه‌تر، اما ممکن است برخی عکس‌های "
                                 "تار یا با زاویه‌ی بد از قلم بیفتند.\nمقدار پیش‌فرض برای اکثر کاربران مناسب است.")
        self.sensitivity_var = tk.DoubleVar(value=47)
        self.sens_value_lbl = ctk.CTkLabel(sens_row, text="متعادل (۴۷٪)", text_color=ACCENT,
                                            font=ctk.CTkFont(size=12, weight="bold"))
        self.sens_value_lbl.pack(side="left")
        slider_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        slider_row.pack(fill="x", padx=20, pady=(0, 15))
        # برای RTL: سخت‌گیر (مقدار بالا) در سمت راست، آسان‌گیر (مقدار پایین) در سمت چپ
        ctk.CTkLabel(slider_row, text="آسان‌گیر", font=ctk.CTkFont(size=11), text_color="#888888").pack(side="left")
        ctk.CTkLabel(slider_row, text="سخت‌گیر", font=ctk.CTkFont(size=11), text_color="#888888").pack(side="right")
        self.sens_slider = ctk.CTkSlider(slider_row, from_=0, to=100, variable=self.sensitivity_var,
                                          progress_color=ACCENT, button_color=ACCENT,
                                          button_hover_color=ACCENT_HOVER, command=self.on_sens_change)
        self.sens_slider.pack(fill="x", expand=True, padx=10, side="left")

        # کپی یا انتقال
        mode_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        mode_row.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(mode_row, text="نحوه‌ی انتقال", font=ctk.CTkFont(size=13, weight="bold")
                     ).pack(side="right")
        add_help_icon(mode_row, "کپی کردن: فایل اصلی در پوشه‌ی مبدأ دست‌نخورده باقی می‌ماند (پیشنهادی و امن‌تر).\n"
                                 "انتقال دادن: فایل اصلی از پوشه‌ی مبدأ حذف و به پوشه‌ی مقصد منتقل می‌شود.")
        self.mode_var = tk.StringVar(value="copy")
        mode_btns = ctk.CTkFrame(settings_card, fg_color="transparent")
        mode_btns.pack(fill="x", padx=20)
        ctk.CTkRadioButton(mode_btns, text="کپی کردن (پیشنهادی)", variable=self.mode_var, value="copy",
                           fg_color=ACCENT).pack(side="right", padx=10)
        ctk.CTkRadioButton(mode_btns, text="انتقال دادن (حذف از مبدأ)", variable=self.mode_var, value="move",
                           fg_color=ACCENT).pack(side="right", padx=10)

        # تبدیل به JPG
        jpg_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        jpg_row.pack(fill="x", padx=20, pady=(15, 18))
        self.convert_jpg_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(jpg_row, text="تبدیل عکس‌های خروجی به JPG با بالاترین کیفیت ممکن",
                        variable=self.convert_jpg_var, fg_color=ACCENT).pack(side="right")
        add_help_icon(jpg_row, "اگر فعال باشد، تمام عکس‌های پیدا‌شده (از جمله فایل‌های HEIC آیفون، PNG و ...) "
                                "در پوشه‌ی خروجی به‌صورت JPG با کیفیت ۹۶٪ (تقریباً بدون افت کیفیت قابل مشاهده) "
                                "ذخیره می‌شوند. توجه: JPG یک فرمت فشرده‌ساز است، پس «بدون افت قابل مشاهده» به‌معنای "
                                "فشرده‌سازی ریاضیِ صد‌درصد بدون تغییر نیست، اما در کیفیت بالا تفاوت تقریباً غیرقابل تشخیص است.")

        # عکس‌های HEIC
        heic_status = "✅ پشتیبانی فعال است" if image_utils.HEIC_SUPPORTED else "❌ کتابخانه‌ی آن نصب نیست"
        heic_lbl = ctk.CTkLabel(scroll, text=f"📱 پشتیبانی از فرمت HEIC (عکس‌های آیفون): {heic_status}",
                                font=ctk.CTkFont(size=12), text_color="#888888", anchor="e")
        heic_lbl.pack(anchor="e", padx=30, pady=(8, 0))

        # دکمه شروع
        start_row = ctk.CTkFrame(scroll, fg_color="transparent")
        start_row.pack(fill="x", padx=30, pady=25)
        self.start_btn = ctk.CTkButton(start_row, text="▶️  شروع جستجو", height=50,
                                       font=ctk.CTkFont(size=16, weight="bold"),
                                       fg_color=SUCCESS, hover_color="#27ae60",
                                       command=self.start_processing)
        self.start_btn.pack(fill="x")

        self.progress = ctk.CTkProgressBar(scroll, height=14, progress_color=ACCENT)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=30, pady=(0, 5))
        self.progress_lbl = ctk.CTkLabel(scroll, text="", font=ctk.CTkFont(size=12), text_color="#888888")
        self.progress_lbl.pack(anchor="e", padx=30)

        self.log_box = ctk.CTkTextbox(scroll, height=220, font=ctk.CTkFont(size=12, family="Consolas"))
        self.log_box.pack(fill="both", expand=True, padx=30, pady=(10, 30))
        self.log_box.configure(state="disabled")
        _setup_rtl_textbox(self.log_box)

    # ---- ابزارهای کمکی رابط کاربری ----
    def _section_header(self, parent, title_text, desc_text):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=30, pady=(18, 2))
        ctk.CTkLabel(row, text=title_text, font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="e")
        if desc_text:
            ctk.CTkLabel(row, text=desc_text, font=ctk.CTkFont(size=11), text_color="#888888",
                        justify="right", anchor="e", wraplength=820).pack(anchor="e")

    def _folder_picker_row(self, parent, var, command, btn_text):
        row = ctk.CTkFrame(parent, fg_color="#1f1f2e", corner_radius=16)
        row.pack(fill="x", padx=30, pady=5)
        inner = ctk.CTkFrame(row, fg_color="transparent")
        inner.pack(fill="x", padx=15, pady=15)
        # RTL: دکمه سمت راست، مسیر انتخابی سمت چپ آن
        ctk.CTkButton(inner, text=btn_text, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      command=command).pack(side="right")
        entry = ctk.CTkEntry(inner, textvariable=var, justify="right", state="readonly")
        entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        return row

    def on_sens_change(self, value):
        labels = [(0, "بسیار آسان‌گیر"), (30, "آسان‌گیر"), (45, "متعادل"), (65, "سخت‌گیر"), (85, "بسیار سخت‌گیر")]
        name = labels[0][1]
        for v, n in labels:
            if value >= v:
                name = n
        self.sens_value_lbl.configure(text=f"{name} ({int(value)}٪)")

    def get_threshold(self):
        import face_engine
        v = self.sensitivity_var.get() / 100.0
        return face_engine.MIN_THRESHOLD + v * (face_engine.MAX_THRESHOLD - face_engine.MIN_THRESHOLD)

    # ---- انتخاب فایل/پوشه ----
    def choose_reference(self):
        paths = filedialog.askopenfilenames(
            title="انتخاب عکس مرجع",
            filetypes=[("تصاویر", "*.jpg *.jpeg *.png *.bmp *.webp *.heic *.heif *.tif *.tiff")],
        )
        if not paths:
            return
        for p in paths:
            if p not in self.ref_paths:
                self.ref_paths.append(p)
        self.refresh_ref_list()

    def remove_reference(self, path):
        self.ref_paths.remove(path)
        self.refresh_ref_list()

    def refresh_ref_list(self):
        for w in self.ref_list_frame.winfo_children():
            w.destroy()
        if not self.ref_paths:
            self.ref_count_lbl.configure(text="هیچ عکسی انتخاب نشده")
            return
        self.ref_count_lbl.configure(text=f"{len(self.ref_paths)} عکس انتخاب شده")
        for p in self.ref_paths:
            row = ctk.CTkFrame(self.ref_list_frame, fg_color="#15151f", corner_radius=10)
            row.pack(fill="x", pady=3)
            # RTL: نام فایل راست، دکمه‌ی حذف چپ
            ctk.CTkLabel(row, text=os.path.basename(p), anchor="e", justify="right"
                         ).pack(side="right", padx=10, fill="x", expand=True)
            ctk.CTkButton(row, text="حذف", width=60, fg_color=DANGER, hover_color="#c0392b",
                         command=lambda p=p: self.remove_reference(p)).pack(side="left", padx=8, pady=6)

    def choose_source(self):
        folder = filedialog.askdirectory(title="انتخاب پوشه‌ی مبدأ")
        if folder:
            self.source_var.set(folder)
            self.refresh_source_count()

    def refresh_source_count(self):
        folder = self.source_var.get()
        if not folder or not os.path.isdir(folder):
            self.source_count_lbl.configure(text="")
            return
        try:
            imgs = image_utils.list_images(folder, recursive=self.recursive_var.get())
            self.source_count_lbl.configure(text=f"📷 {len(imgs)} فایل تصویری در این پوشه پیدا شد.")
        except Exception:
            self.source_count_lbl.configure(text="")

    def choose_output(self):
        folder = filedialog.askdirectory(title="انتخاب پوشه‌ی مقصد")
        if folder:
            self.output_var.set(folder)

    # ---- پردازش اصلی ----
    def append_log(self, text):
        self.log_box.configure(state="normal")
        _insert_rtl_log(self.log_box, text)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start_processing(self):
        if installer.missing_packages():
            messagebox.showwarning(APP_TITLE, "ابتدا باید از تب «نصب پیش‌نیازها» کتابخانه‌ها را نصب کنید.")
            return
        if not self.ref_paths:
            messagebox.showwarning(APP_TITLE, "لطفاً حداقل یک عکس مرجع از خودتان انتخاب کنید.")
            return
        source = self.source_var.get()
        output = self.output_var.get()
        if not source or not os.path.isdir(source):
            messagebox.showwarning(APP_TITLE, "لطفاً پوشه‌ی مبدأ را به‌درستی انتخاب کنید.")
            return
        if not output:
            messagebox.showwarning(APP_TITLE, "لطفاً پوشه‌ی مقصد را انتخاب کنید.")
            return
        if os.path.abspath(source) == os.path.abspath(output):
            messagebox.showwarning(APP_TITLE, "پوشه‌ی مبدأ و مقصد نمی‌توانند یکی باشند.")
            return

        os.makedirs(output, exist_ok=True)

        self.start_btn.configure(state="disabled", text="⏳ در حال پردازش ...")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self.progress.set(0)

        ref_paths = list(self.ref_paths)
        recursive = self.recursive_var.get()
        mode = self.mode_var.get()
        convert_jpg = self.convert_jpg_var.get()
        threshold = self.get_threshold()

        def task(log, progress, done):
            import face_engine
            log("در حال آماده‌سازی موتور تشخیص چهره ...")
            engine = face_engine.FaceEngine()

            log(f"در حال تحلیل {len(ref_paths)} عکس مرجع ...")
            ref_embeddings = []
            for p in ref_paths:
                img = image_utils.imread_unicode(p)
                if img is None:
                    log(f"  ✗ خواندن «{os.path.basename(p)}» ناموفق بود.")
                    continue
                faces = engine.detect_faces(img)
                if len(faces) == 0:
                    log(f"  ✗ هیچ چهره‌ای در «{os.path.basename(p)}» پیدا نشد.")
                    continue
                # بزرگ‌ترین چهره (احتمالاً سوژه‌ی اصلی عکس) انتخاب می‌شود
                main_face = max(faces, key=lambda f: f[2] * f[3])
                emb = engine.get_embedding(img, main_face)
                ref_embeddings.append(emb)
                log(f"  ✓ «{os.path.basename(p)}» تحلیل شد.")

            if not ref_embeddings:
                log("✗ هیچ چهره‌ای در عکس‌های مرجع پیدا نشد. لطفاً عکس‌های واضح‌تری انتخاب کنید.")
                done(False, None)
                return

            log("در حال جستجوی فایل‌های تصویری در پوشه‌ی مبدأ ...")
            all_images = image_utils.list_images(source, recursive=recursive)
            total = len(all_images)
            log(f"تعداد {total} عکس پیدا شد. شروع بررسی ...\n")

            matched = 0
            skipped = 0
            start_time = time.time()

            for i, path in enumerate(all_images):
                img = image_utils.imread_unicode(path)
                if img is None:
                    skipped += 1
                    log(f"[{i+1}/{total}] ✗ خواندن ناموفق: {os.path.basename(path)}")
                    progress((i + 1) / total)
                    continue

                found, score, n_faces = engine.image_contains_person(img, ref_embeddings, threshold)
                name = os.path.basename(path)
                if found:
                    matched += 1
                    base, ext = os.path.splitext(name)
                    if convert_jpg:
                        dest = image_utils.unique_destination(os.path.join(output, base + ".jpg"))
                        image_utils.save_as_jpg(path, dest)
                        if mode == "move":
                            try:
                                os.remove(path)
                            except Exception:
                                pass
                    else:
                        dest = image_utils.unique_destination(os.path.join(output, name))
                        if mode == "copy":
                            image_utils.copy_file_unicode(path, dest)
                        else:
                            image_utils.move_file_unicode(path, dest)
                    log(f"[{i+1}/{total}] ✅ پیدا شد ({score:.2f}) — {name}")
                else:
                    log(f"[{i+1}/{total}] ⬜ {name}  (چهره‌ها: {n_faces}, بیشترین شباهت: {score:.2f})")

                progress((i + 1) / total)

            elapsed = time.time() - start_time
            log(f"\n🎉 پردازش تمام شد در {elapsed:.0f} ثانیه.")
            log(f"📊 از مجموع {total} عکس، {matched} عکس حاوی شما پیدا و در پوشه‌ی مقصد ذخیره شد.")
            if skipped:
                log(f"⚠ {skipped} فایل قابل خواندن نبود (احتمالاً خراب یا فرمت پشتیبانی‌نشده).")
            done(True, matched)

        self.job = BackgroundJob(task)
        self.job.start()
        self.after(80, self.poll_job)

    def poll_job(self):
        if self.job is None:
            return
        try:
            while True:
                kind, payload = self.job.q.get_nowait()
                if kind == "log":
                    self.append_log(payload)
                elif kind == "progress":
                    self.progress.set(payload)
                    self.progress_lbl.configure(text=f"{payload*100:.0f}٪")
                elif kind == "done":
                    ok, matched = payload
                    self.start_btn.configure(state="normal", text="▶️  شروع جستجو")
                    if ok and matched:
                        if messagebox.askyesno(APP_TITLE, f"{matched} عکس پیدا شد!\nآیا می‌خواهید پوشه‌ی خروجی باز شود؟"):
                            self.open_output_folder()
                    self.job = None
                    return
        except queue.Empty:
            pass
        self.after(80, self.poll_job)

    def open_output_folder(self):
        folder = self.output_var.get()
        if not folder:
            return
        try:
            if sys.platform == "win32":
                os.startfile(folder)
            elif sys.platform == "darwin":
                os.system(f'open "{folder}"')
            else:
                os.system(f'xdg-open "{folder}"')
        except Exception:
            pass


# ---------------------------------------------------------------------------
# صفحه‌ی ۴: تنظیمات
# ---------------------------------------------------------------------------
class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        title = ctk.CTkLabel(self, text="🎛️ تنظیمات", font=ctk.CTkFont(size=24, weight="bold"))
        title.pack(anchor="e", padx=30, pady=(25, 15))

        card = ctk.CTkFrame(self, fg_color="#1f1f2e", corner_radius=16)
        card.pack(fill="x", padx=30, pady=5)

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=20)
        # RTL: عنوان سمت راست، منو سمت چپ
        ctk.CTkLabel(row, text="حالت نمایش", font=ctk.CTkFont(size=14, weight="bold"),
                     anchor="e").pack(side="right", padx=(0, 10))
        mode_menu = ctk.CTkOptionMenu(row, values=["تاریک", "روشن", "سیستم"], command=self.change_mode,
                                       fg_color=ACCENT, button_color=ACCENT, button_hover_color=ACCENT_HOVER)
        mode_menu.set("تاریک")
        mode_menu.pack(side="right")

        about = ctk.CTkFrame(self, fg_color="#1f1f2e", corner_radius=16)
        about.pack(fill="x", padx=30, pady=20)
        ctk.CTkLabel(about, text="درباره‌ی برنامه", font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(anchor="e", padx=20, pady=(15, 5))
        ctk.CTkLabel(
            about,
            text=f"{APP_TITLE} — نسخه‌ی {APP_VERSION}\n"
                 "تشخیص چهره با مدل‌های متن‌باز YuNet و SFace (پروژه‌ی OpenCV)\n"
                 "تمام پردازش‌ها به‌صورت کاملاً محلی (Offline) روی سیستم شما انجام می‌شود.",
            font=ctk.CTkFont(size=12), text_color="#888888", justify="right", anchor="e",
        ).pack(anchor="e", padx=20, pady=(0, 20))

    def change_mode(self, value):
        mapping = {"تاریک": "dark", "روشن": "light", "سیستم": "system"}
        ctk.set_appearance_mode(mapping.get(value, "dark"))


# ---------------------------------------------------------------------------
# پنجره‌ی اصلی برنامه
# ---------------------------------------------------------------------------
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1150x760")
        self.minsize(950, 650)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # نوار کناری — سمت راست برای چیدمان فارسی
        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color="#15151f")
        sidebar.grid(row=0, column=1, sticky="nse")
        sidebar.grid_propagate(False)

        logo = ctk.CTkLabel(sidebar, text="📸", font=ctk.CTkFont(size=40))
        logo.pack(pady=(30, 0))
        ctk.CTkLabel(sidebar, text=APP_TITLE, font=ctk.CTkFont(size=16, weight="bold"),
                     justify="right", anchor="e").pack(fill="x", padx=15, pady=(5, 30))

        self.nav_buttons = {}
        nav_items = [
            ("dashboard",  "داشبورد  🏠"),
            ("install",    "نصب پیش‌نیازها  ⚙️"),
            ("sort",       "جداسازی عکس‌ها  🔍"),
            ("settings",   "تنظیمات  🎛️"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(sidebar, text=label, anchor="e", fg_color="transparent",
                                hover_color="#26263a", font=ctk.CTkFont(size=14),
                                height=44, command=lambda k=key: self.show_page(k))
            btn.pack(fill="x", padx=15, pady=4)
            self.nav_buttons[key] = btn

        # محتوای اصلی — سمت چپِ نوار کناری
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.dashboard = DashboardPage(container, self)
        self.install_page = InstallPage(container, self)
        self.sort_page = SortPage(container, self)
        self.settings_page = SettingsPage(container, self)

        self.pages = {
            "dashboard": self.dashboard,
            "install": self.install_page,
            "sort": self.sort_page,
            "settings": self.settings_page,
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

        self.show_page("dashboard")

    def show_page(self, key):
        self.pages[key].tkraise()
        for k, btn in self.nav_buttons.items():
            btn.configure(fg_color=ACCENT if k == key else "transparent")
        if key == "dashboard":
            self.dashboard.refresh_status()
        if key == "install":
            self.install_page.refresh_status()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
