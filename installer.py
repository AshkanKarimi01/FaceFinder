# -*- coding: utf-8 -*-
"""
installer.py
مدیریت نصب پیش‌نیازهای نرم‌افزاری (کتابخانه‌های پایتون) و دانلود مدل‌های هوش مصنوعی.

توجه: نصب خود "پایتون" در فایل Setup_and_Run.bat انجام می‌شود (چون تا زمانی‌که
پایتون نصب نشده، این برنامه اصلاً اجرا نمی‌شود). این فایل فقط مسئول کتابخانه‌ها
و مدل‌های هوش مصنوعی است که همگی از طریق میرور ایرانی لیارا (یا در صورت نیاز،
PyPI اصلی به‌عنوان جایگزین) دریافت می‌شوند.
"""

import sys
import subprocess
import importlib.util

# میرور ایرانی لیارا برای دانلود پرسرعت و بدون تحریم کتابخانه‌های پایتون
LIARA_PYPI_MIRROR = "https://package-mirror.liara.ir/repository/pypi/simple"

# نام پکیج pip : نام ماژول import شونده در پایتون
REQUIRED_PACKAGES = [
    ("customtkinter", "customtkinter"),
    ("opencv-python", "cv2"),
    ("pillow", "PIL"),
    ("pillow-heif", "pillow_heif"),
    ("numpy", "numpy"),
    ("python-bidi", "bidi"),
    ("arabic-reshaper", "arabic_reshaper"),
]


def is_installed(module_name):
    return importlib.util.find_spec(module_name) is not None


def check_all():
    """دیکشنری {نام‌پکیج: نصب‌شده؟} را برمی‌گرداند."""
    return {pkg: is_installed(mod) for pkg, mod in REQUIRED_PACKAGES}


def missing_packages():
    return [pkg for pkg, mod in REQUIRED_PACKAGES if not is_installed(mod)]


def _run_pip(args, log):
    """یک دستور pip را اجرا کرده و خروجی آن را خط‌به‌خط به تابع log می‌فرستد."""
    cmd = [sys.executable, "-m", "pip"] + args
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NO_WINDOW
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
    )
    for line in process.stdout:
        line = line.rstrip()
        if line:
            log(line)
    process.wait()
    return process.returncode == 0


def install_all(log=print, progress=None, use_mirror=True):
    """
    تمام کتابخانه‌های مورد نیاز را نصب می‌کند.
    ابتدا میرور لیارا امتحان می‌شود؛ در صورت شکست، PyPI اصلی به‌عنوان جایگزین
    استفاده می‌شود (مثلاً وقتی کاربر از خارج ایران استفاده می‌کند).
    """
    to_install = [pkg for pkg, mod in REQUIRED_PACKAGES if not is_installed(mod)]
    if not to_install:
        log("✓ همه‌ی کتابخانه‌های مورد نیاز از قبل نصب هستند.")
        if progress:
            progress(1.0)
        return True

    log("در حال به‌روزرسانی pip ...")
    _run_pip(["install", "--upgrade", "pip", "--index-url", LIARA_PYPI_MIRROR, "--quiet"], log)

    total = len(to_install)
    for i, pkg in enumerate(to_install):
        log(f"\n── نصب «{pkg}» ({i+1} از {total}) از میرور ایرانی لیارا ──")
        ok = _run_pip(["install", pkg, "--index-url", LIARA_PYPI_MIRROR], log)
        if not ok:
            log(f"⚠ نصب «{pkg}» از میرور لیارا ناموفق بود؛ تلاش از سرور اصلی PyPI ...")
            ok = _run_pip(["install", pkg], log)
        if not ok:
            log(f"✗ نصب «{pkg}» ناموفق بود.")
            return False
        if progress:
            progress((i + 1) / total)

    still_missing = missing_packages()
    if still_missing:
        log(f"✗ این کتابخانه‌ها همچنان نصب نشده‌اند: {', '.join(still_missing)}")
        return False

    log("\n✓ تمام کتابخانه‌ها با موفقیت نصب شدند.")
    return True
