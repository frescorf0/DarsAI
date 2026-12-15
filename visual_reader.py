import base64
import io
import os
import shutil
from functools import lru_cache

MIN_TEXT_CHARS = 80
OCR_ENOUGH_CHARS = 80
MAX_OCR_PAGES = 60
MAX_VISION_PAGES = 20
MAX_VISION_FAILS = 2

WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

VISION_PROMPT = (
    "هذه صورة من ملف دراسي. اكتب النص الظاهر فيها بدقة كما هو، ثم صف أي رسم "
    "أو مخطط أو جدول وصفاً موجزاً ودقيقاً يفيد في الإجابة عن أسئلة دراسية. "
    "لا تضف معلومات من عندك. إذا كانت الصورة بلا محتوى مفيد (شعار أو زخرفة) "
    "أجب بكلمة EMPTY فقط."
)


class VisualBudget:
    def __init__(self, report=None):
        self.report = report if report is not None else []
        self.ocr_pages = 0
        self.vision_pages = 0
        self.vision_fails = 0
        self._noted = set()

    def note(self, key, message):
        if key not in self._noted:
            self._noted.add(key)
            self.report.append(message)

    def summary(self):
        parts = []
        if self.ocr_pages:
            parts.append(f"OCR: {self.ocr_pages} صفحة")
        if self.vision_pages:
            parts.append(f"Gemini Vision: {self.vision_pages} صفحة")
        if parts:
            self.report.append("قراءة الصور: " + " · ".join(parts))


@lru_cache(maxsize=1)
def ocr_status():
    try:
        import pytesseract
        from PIL import Image  # noqa: F401
    except Exception:
        return False, None, "مكتبة pytesseract أو Pillow غير مثبتة"

    cmd = os.environ.get("TESSERACT_CMD")
    if not cmd and not shutil.which("tesseract") and os.path.exists(WINDOWS_TESSERACT):
        cmd = WINDOWS_TESSERACT
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd

    try:
        langs = set(pytesseract.get_languages(config=""))
    except Exception:
        return False, None, "برنامج Tesseract غير مثبت أو غير موجود في PATH"

    use = [lang for lang in ("ara", "eng", "fra") if lang in langs]    
    if not use:
        return False, None, "حزم اللغة ara/eng/fra  غير مثبتة في Tesseract"
    warning = "" if "ara" in use else "حزمة العربية (ara) غير مثبتة، سيُقرأ الإنجليزي فقط"
    return True, "+".join(use), warning


def ocr_image(png_bytes, lang):
    import pytesseract
    from PIL import Image

    with Image.open(io.BytesIO(png_bytes)) as img:
        return pytesseract.image_to_string(img.convert("RGB"), lang=lang).strip()


def describe_image(png_bytes):
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return None

    from langchain_core.messages import HumanMessage
    from langchain_google_genai import ChatGoogleGenerativeAI
    from step4_rag_pipeline import MODELS

    b64 = base64.b64encode(png_bytes).decode("ascii")
    message = HumanMessage(
        content=[
            {"type": "text", "text": VISION_PROMPT},
            {"type": "image_url", "image_url": f"data:image/png;base64,{b64}"},
        ]
    )
    for model in MODELS:
        try:
            llm = ChatGoogleGenerativeAI(
                model=model, temperature=0, max_retries=1, google_api_key=api_key
            )
            out = llm.invoke([message]).content
            if isinstance(out, list):
                out = "".join(
                    p.get("text", "") if isinstance(p, dict) else str(p) for p in out
                )
            out = (out or "").strip()
            return "" if out.upper().startswith("EMPTY") else out
        except Exception:
            continue
    return None


def _vision(png_bytes, budget):
    if not os.environ.get("GEMINI_API_KEY"):
        budget.note("novision", "⚠️ Gemini Vision غير متاح: GEMINI_API_KEY غير مضبوط")
        return ""
    if budget.vision_pages >= MAX_VISION_PAGES:
        budget.note(
            "visioncap",
            f"⚠️ وصلنا حد Gemini Vision ({MAX_VISION_PAGES} صفحة لكل ملف)، وتُركت بقية الصور",
        )
        return ""
    if budget.vision_fails >= MAX_VISION_FAILS:
        return ""

    result = describe_image(png_bytes)
    budget.vision_pages += 1
    if result is None:
        budget.vision_fails += 1
        if budget.vision_fails >= MAX_VISION_FAILS:
            budget.note("visionfail", "⚠️ تعذّر استعمال Gemini Vision (ازدحام أو حد الطلبات)، وتوقفنا عنه لهذا الملف")
        return ""
    budget.vision_fails = 0
    return f"[محتوى الصورة] {result}" if result else ""


def read_visual(png_bytes, text_len, big_image, budget):
    if text_len >= MIN_TEXT_CHARS:
        if not big_image:
            return ""
        return _vision(png_bytes, budget)

    ocr_text = ""
    ok, lang, message = ocr_status()
    if not ok:
        budget.note("noocr", f"⚠️ OCR غير متاح: {message}")
    else:
        if message:
            budget.note("ocrlang", f"⚠️ {message}")
        if budget.ocr_pages < MAX_OCR_PAGES:
            try:
                ocr_text = ocr_image(png_bytes, lang)
            except Exception:
                ocr_text = ""
            budget.ocr_pages += 1
        else:
            budget.note("ocrcap", f"⚠️ وصلنا حد OCR ({MAX_OCR_PAGES} صفحة لكل ملف)")

    if len(ocr_text) >= OCR_ENOUGH_CHARS:
        return ocr_text

    vision_text = _vision(png_bytes, budget)
    if vision_text:
        return vision_text
    return ocr_text