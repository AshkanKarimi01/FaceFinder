# -*- coding: utf-8 -*-
"""
face_engine.py
موتور تشخیص و شناسایی چهره.

از دو مدل رسمی و متن‌باز OpenCV استفاده می‌شود:
  - YuNet  : برای پیدا کردن (تشخیص) چهره‌ها داخل عکس، حتی در عکس‌های دسته‌جمعی
             و با زاویه‌های مختلف صورت.
  - SFace  : برای استخراج "امضای عددی" منحصربه‌فرد هر چهره و مقایسه‌ی آن با
             چهره‌ی مرجع (خود کاربر) جهت تشخیص اینکه آیا همان شخص است یا خیر.

این دو مدل توسط خود تیم OpenCV آموزش داده و منتشر شده‌اند و دقت بسیار بالایی
(حدود ۹۹.۶٪ روی دیتاست استاندارد LFW) دارند.
"""

import os
import urllib.request
import cv2

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
DETECT_MODEL_PATH = os.path.join(MODEL_DIR, "face_detection_yunet.onnx")
RECOG_MODEL_PATH = os.path.join(MODEL_DIR, "face_recognition_sface.onnx")

# آستانه‌ی پیشنهادی رسمی OpenCV برای شباهت کسینوسی (Cosine Similarity)
# هرچه عدد بالاتر برود، تشخیص سخت‌گیرانه‌تر (دقیق‌تر ولی محتاط‌تر) می‌شود.
DEFAULT_THRESHOLD = 0.363
MIN_THRESHOLD = 0.20   # آسان‌گیر
MAX_THRESHOLD = 0.55   # بسیار سخت‌گیر

# منابع دانلود مدل‌ها (فایل‌های رسمی پروژه OpenCV Zoo)
MODEL_SOURCES = {
    DETECT_MODEL_PATH: [
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "https://github.com/opencv/opencv_zoo/raw/master/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    ],
    RECOG_MODEL_PATH: [
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "https://github.com/opencv/opencv_zoo/raw/master/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
    ],
}

# حداقل اندازه‌ی معتبر هر فایل (برای تشخیص دانلود ناقص/خراب)
MIN_VALID_SIZE = {
    DETECT_MODEL_PATH: 100_000,        # ~233 کیلوبایت
    RECOG_MODEL_PATH: 10_000_000,      # ~37 مگابایت
}


def models_ready():
    for path in MODEL_SOURCES:
        if not os.path.isfile(path) or os.path.getsize(path) < MIN_VALID_SIZE[path]:
            return False
    return True


def download_models(log=print, progress=None):
    """
    دانلود مدل‌های هوش مصنوعی تشخیص چهره (در صورت نیاز).
    log: تابعی برای چاپ پیام (مثلاً print یا یک تابع متصل به رابط کاربری)
    progress: تابعی که با یک عدد بین ۰ تا ۱ صدا زده می‌شود (درصد پیشرفت)
    """
    os.makedirs(MODEL_DIR, exist_ok=True)
    for dest, urls in MODEL_SOURCES.items():
        name = os.path.basename(dest)
        if os.path.isfile(dest) and os.path.getsize(dest) >= MIN_VALID_SIZE[dest]:
            log(f"✓ مدل «{name}» از قبل دانلود شده است.")
            continue

        success = False
        last_error = None
        for url in urls:
            try:
                log(f"⬇ در حال دانلود مدل «{name}» ...")
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    total = int(resp.headers.get("Content-Length", 0))
                    downloaded = 0
                    tmp_path = dest + ".part"
                    with open(tmp_path, "wb") as f:
                        while True:
                            chunk = resp.read(131072)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress and total:
                                progress(downloaded / total)
                    if os.path.getsize(tmp_path) < MIN_VALID_SIZE[dest]:
                        raise IOError("فایل دانلودشده ناقص است.")
                    os.replace(tmp_path, dest)
                log(f"✓ مدل «{name}» با موفقیت دانلود شد.")
                success = True
                break
            except Exception as e:
                last_error = e
                log("✗ دانلود از یک منبع ناموفق بود، تلاش با منبع بعدی ...")
        if not success:
            raise RuntimeError(
                f"دانلود مدل «{name}» ناموفق بود. لطفاً اتصال اینترنت (یا فیلترشکن) "
                f"خود را بررسی کرده و دوباره تلاش کنید.\nجزئیات خطا: {last_error}"
            )


class FaceEngine:
    """کلاس اصلی تشخیص و مقایسه‌ی چهره."""

    def __init__(self, detection_confidence=0.6):
        if not models_ready():
            download_models()
        self.detector = cv2.FaceDetectorYN.create(
            DETECT_MODEL_PATH, "", (320, 320),
            score_threshold=detection_confidence,
            nms_threshold=0.3,
            top_k=5000,
        )
        self.recognizer = cv2.FaceRecognizerSF.create(RECOG_MODEL_PATH, "")

    def detect_faces(self, bgr_image):
        """تمام چهره‌های موجود در یک عکس را پیدا می‌کند (مناسب عکس‌های دسته‌جمعی)."""
        h, w = bgr_image.shape[:2]
        if h == 0 or w == 0:
            return []
        # YuNet برای عکس‌های خیلی بزرگ کمی کند می‌شود؛ با حفظ نسبت تصویر را
        # به اندازه‌ی معقولی محدود می‌کنیم تا هم سرعت و هم دقت خوب بماند.
        max_side = 1600
        scale = 1.0
        work_img = bgr_image
        if max(h, w) > max_side:
            scale = max_side / max(h, w)
            work_img = cv2.resize(bgr_image, (int(w * scale), int(h * scale)))

        wh, ww = work_img.shape[:2]
        self.detector.setInputSize((ww, wh))
        _, faces = self.detector.detect(work_img)
        if faces is None:
            return []
        if scale != 1.0:
            faces = faces.copy()
            faces[:, :14] /= scale  # bbox + ۵ نقطه‌ی لندمارک را به مقیاس اصلی برمی‌گردانیم
        return faces

    def get_embedding(self, bgr_image, face_row):
        """امضای عددی (embedding) یک چهره‌ی مشخص را استخراج می‌کند."""
        aligned = self.recognizer.alignCrop(bgr_image, face_row)
        return self.recognizer.feature(aligned)

    def similarity(self, feat1, feat2):
        """میزان شباهت دو امضای عددی (هرچه بیشتر، شبیه‌تر). بازه‌ی معمول ۰ تا ۱."""
        return self.recognizer.match(feat1, feat2, cv2.FaceRecognizerSF_FR_COSINE)

    def best_match_score(self, reference_embeddings, embedding):
        """بیشترین شباهت بین یک چهره و لیستی از چهره‌های مرجع را برمی‌گرداند."""
        best = -1.0
        for ref in reference_embeddings:
            score = self.similarity(ref, embedding)
            if score > best:
                best = score
        return best

    def image_contains_person(self, bgr_image, reference_embeddings, threshold=DEFAULT_THRESHOLD):
        """
        بررسی می‌کند آیا شخص مرجع در این عکس حضور دارد یا نه.
        خروجی: (پیدا شد یا نه, بهترین امتیاز شباهت, تعداد چهره‌های پیدا شده در عکس)
        """
        faces = self.detect_faces(bgr_image)
        if len(faces) == 0:
            return False, 0.0, 0
        best_overall = -1.0
        for face in faces:
            try:
                emb = self.get_embedding(bgr_image, face)
            except Exception:
                continue
            score = self.best_match_score(reference_embeddings, emb)
            if score > best_overall:
                best_overall = score
        return best_overall >= threshold, max(best_overall, 0.0), len(faces)
