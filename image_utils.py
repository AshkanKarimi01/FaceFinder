# -*- coding: utf-8 -*-
"""
image_utils.py
ابزارهای کمکی برای خواندن/نوشتن تصاویر.
- پشتیبانی کامل از مسیرهای فارسی/یونیکد (ویندوز با cv2.imread مشکل دارد، اینجا حل شده)
- پشتیبانی از فرمت HEIC/HEIF (عکس‌های آیفون) از طریق pillow-heif
- اصلاح خودکار چرخش عکس بر اساس اطلاعات EXIF
- تبدیل با کیفیت بسیار بالا (نزدیک به بدون افت) به JPG
"""

import os
import numpy as np
import cv2
from PIL import Image, ImageOps

# تلاش برای فعال‌سازی پشتیبانی HEIC/HEIF
HEIC_SUPPORTED = False
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIC_SUPPORTED = True
except Exception:
    HEIC_SUPPORTED = False

# فرمت‌های تصویری پشتیبانی‌شده برای جستجو در پوشه‌ها
IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff",
    ".heic", ".heif",
}


def list_images(folder, recursive=True):
    """لیست تمام فایل‌های تصویری پشتیبانی‌شده داخل یک پوشه را برمی‌گرداند."""
    result = []
    if recursive:
        for root, _dirs, files in os.walk(folder):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in IMAGE_EXTENSIONS:
                    result.append(os.path.join(root, f))
    else:
        for f in os.listdir(folder):
            full = os.path.join(folder, f)
            if os.path.isfile(full) and os.path.splitext(f)[1].lower() in IMAGE_EXTENSIONS:
                result.append(full)
    return sorted(result)


def is_heic(path):
    return os.path.splitext(path)[1].lower() in (".heic", ".heif")


def imread_unicode(path):
    """
    یک عکس را از هر مسیری (حتی با حروف فارسی) می‌خواند و آن را به صورت
    آرایه‌ی BGR (سازگار با OpenCV) برمی‌گرداند. جهت عکس بر اساس EXIF
    به‌صورت خودکار درست می‌شود. در صورت خطا None برمی‌گرداند.
    """
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)  # اصلاح چرخش بر اساس EXIF
            img = img.convert("RGB")
            arr = np.array(img)
            return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def save_as_jpg(source, dest_path, quality=96):
    """
    تصویر را با حداکثر کیفیت ممکن (تقریباً بدون افت محسوس) به صورت JPG ذخیره می‌کند.
    source می‌تواند مسیر یک فایل یا یک آرایه‌ی BGR (numpy) باشد.
    """
    if isinstance(source, str):
        with Image.open(source) as img:
            img = ImageOps.exif_transpose(img)
            img = img.convert("RGB")
            _save_pil_jpg(img, dest_path, quality)
    else:
        rgb = cv2.cvtColor(source, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb)
        _save_pil_jpg(img, dest_path, quality)


def _save_pil_jpg(pil_img, dest_path, quality):
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    pil_img.save(
        dest_path, "JPEG",
        quality=quality,
        subsampling=0,   # 4:4:4 — بالاترین کیفیت رنگ، حداقل افت
        optimize=True,
    )


def copy_file_unicode(src, dst):
    """کپی کردن فایل با پشتیبانی کامل از مسیرهای یونیکد/فارسی."""
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    with open(src, "rb") as fsrc:
        data = fsrc.read()
    with open(dst, "wb") as fdst:
        fdst.write(data)


def move_file_unicode(src, dst):
    copy_file_unicode(src, dst)
    try:
        os.remove(src)
    except Exception:
        pass


def unique_destination(dest_path):
    """
    اگر فایلی با همین نام در مقصد وجود داشته باشد، یک شماره به انتهای نام
    اضافه می‌کند تا فایل قبلی بازنویسی (overwrite) نشود.
    """
    if not os.path.exists(dest_path):
        return dest_path
    base, ext = os.path.splitext(dest_path)
    i = 1
    while True:
        candidate = f"{base} ({i}){ext}"
        if not os.path.exists(candidate):
            return candidate
        i += 1


def make_thumbnail(path, size=(96, 96)):
    """برای نمایش پیش‌نمایش کوچک در رابط کاربری استفاده می‌شود."""
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)
            img = img.convert("RGB")
            img.thumbnail(size)
            return img
    except Exception:
        return None
