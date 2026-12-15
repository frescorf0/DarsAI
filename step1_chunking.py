import io
import json
import os
import re
import shutil

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from visual_reader import MIN_TEXT_CHARS, VisualBudget, read_visual

base_dir = os.path.dirname(os.path.abspath(__file__))
DEFAULT_USER_ID = "default_user"

SUPPORTED_EXTENSIONS = ("pdf", "pptx")
BIG_IMAGE_RATIO = 0.25
SMALL_IMAGE_RATIO = 0.08
RENDER_DPI = 200
MAX_PICTURES_PER_SLIDE = 3


def sanitize_user_id(user_id):
    if not user_id or not isinstance(user_id, str):
        return DEFAULT_USER_ID
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", user_id)
    return cleaned or DEFAULT_USER_ID


def user_dir(user_id=DEFAULT_USER_ID):
    return os.path.join(base_dir, "data", "users", sanitize_user_id(user_id))


def chats_root_dir(user_id=DEFAULT_USER_ID):
    return os.path.join(user_dir(user_id), "chats")


def chat_dir(chat_id, user_id=DEFAULT_USER_ID):
    safe_chat = re.sub(r"[^A-Za-z0-9_-]", "", str(chat_id)) or "default_chat"
    return os.path.join(chats_root_dir(user_id), safe_chat)


def chunks_path(chat_id, user_id=DEFAULT_USER_ID):
    return os.path.join(chat_dir(chat_id, user_id), "chunks.json")


def load_chunks(chat_id, user_id=DEFAULT_USER_ID):
    path = chunks_path(chat_id, user_id)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_chunks(chat_id, chunks, user_id=DEFAULT_USER_ID):
    target_dir = chat_dir(chat_id, user_id)
    os.makedirs(target_dir, exist_ok=True)
    with open(chunks_path(chat_id, user_id), "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)


def _read_bytes(file):
    if hasattr(file, "getvalue"):
        return file.getvalue()
    if hasattr(file, "seek"):
        file.seek(0)
    return file.read()


def _store_pages(pages, source_name, chat_id, user_id):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
    )
    new_chunks = []
    for p in pages:
        for piece in splitter.split_text(p["text"]):
            new_chunks.append({
                "text": piece,
                "source": source_name,
                "page_number": p["page_number"],
            })
    existing = [
        c for c in load_chunks(chat_id, user_id) if c["source"] != source_name
    ]
    existing.extend(new_chunks)
    save_chunks(chat_id, existing, user_id)
    return len(new_chunks)


def _page_has_images(page):
    try:
        return len(page.images) > 0
    except Exception:
        return True


def _largest_image_ratio(fitz_page):
    try:
        rect = fitz_page.rect
        page_area = float(rect.width * rect.height) or 1.0
        best = 0.0
        for info in fitz_page.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            x0, y0 = max(x0, rect.x0), max(y0, rect.y0)
            x1, y1 = min(x1, rect.x1), min(y1, rect.y1)
            area = max(0.0, x1 - x0) * max(0.0, y1 - y0)
            best = max(best, area / page_area)
        return best
    except Exception:
        return 0.0


def _read_pdf_pages(file, budget):
    data = _read_bytes(file)
    reader = PdfReader(io.BytesIO(data))

    doc = None
    try:
        import fitz

        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        budget.note("nofitz", "⚠️ مكتبة pymupdf غير مثبتة، فلن تُقرأ الصور داخل الـ PDF")

    pages = []
    try:
        for i, page in enumerate(reader.pages):
            text = (page.extract_text() or "").strip()
            extra = ""
            needs_look = len(text) < MIN_TEXT_CHARS or _page_has_images(page)
            if doc is not None and needs_look:
                fitz_page = doc[i]
                big = _largest_image_ratio(fitz_page) >= BIG_IMAGE_RATIO
                if len(text) < MIN_TEXT_CHARS or big:
                    png = fitz_page.get_pixmap(dpi=RENDER_DPI).tobytes("png")
                    extra = read_visual(png, len(text), big, budget)
            full = "\n".join(part for part in (text, extra) if part)
            if full.strip():
                pages.append({"text": full, "page_number": i + 1})
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass
    return pages


def _picture_png(shape):
    from PIL import Image

    blob = shape.image.blob
    with Image.open(io.BytesIO(blob)) as img:
        out = io.BytesIO()
        img.convert("RGB").save(out, format="PNG")
        return out.getvalue()


def _read_pptx_pages(file, budget):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    prs = Presentation(io.BytesIO(_read_bytes(file)))
    slide_area = float(prs.slide_width * prs.slide_height) or 1.0
    pages = []

    for i, slide in enumerate(prs.slides):
        texts = []
        pictures = []

        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
                    walk(sh.shapes)
                    continue
                if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                    t = sh.text_frame.text.strip()
                    if t:
                        texts.append(t)
                if getattr(sh, "has_table", False) and sh.has_table:
                    for row in sh.table.rows:
                        cells = [c.text.strip() for c in row.cells if c.text.strip()]
                        if cells:
                            texts.append(" | ".join(cells))
                if hasattr(sh, "image"):
                    pictures.append(sh)

        walk(slide.shapes)

        slide_text = "\n".join(texts)
        notes_text = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes_text = slide.notes_slide.notes_text_frame.text.strip()

        extras = []
        pictures.sort(key=lambda s: (s.width or 0) * (s.height or 0), reverse=True)
        for pic in pictures[:MAX_PICTURES_PER_SLIDE]:
            ratio = ((pic.width or 0) * (pic.height or 0)) / slide_area
            if ratio < SMALL_IMAGE_RATIO:
                continue
            try:
                png = _picture_png(pic)
            except Exception:
                continue
            got = read_visual(png, len(slide_text), ratio >= BIG_IMAGE_RATIO, budget)
            if got:
                extras.append(got)

        parts = [slide_text] + extras
        if notes_text:
            parts.append(f"ملاحظات المتحدث: {notes_text}")
        full = "\n".join(p for p in parts if p)
        if full.strip():
            pages.append({"text": full, "page_number": i + 1})
    return pages


def chunk_pdf(file, source_name, chat_id, user_id=DEFAULT_USER_ID, report=None):
    budget = VisualBudget(report)
    pages = _read_pdf_pages(file, budget)
    budget.summary()
    return _store_pages(pages, source_name, chat_id, user_id)


def chunk_pptx(file, source_name, chat_id, user_id=DEFAULT_USER_ID, report=None):
    budget = VisualBudget(report)
    try:
        pages = _read_pptx_pages(file, budget)
    except ImportError:
        budget.note("nopptx", "⚠️ مكتبة python-pptx غير مثبتة")
        return 0
    budget.summary()
    return _store_pages(pages, source_name, chat_id, user_id)


def chunk_document(file, source_name, chat_id, user_id=DEFAULT_USER_ID, report=None):
    ext = os.path.splitext(source_name)[1].lower().lstrip(".")
    if ext == "pptx":
        return chunk_pptx(file, source_name, chat_id, user_id, report)
    return chunk_pdf(file, source_name, chat_id, user_id, report)


def count_document_pages(file, source_name):
    """عدد صفحات PDF أو شرائح PPTX قبل المعالجة الثقيلة. يُرجع None إن تعذّر العد."""
    ext = os.path.splitext(source_name)[1].lower().lstrip(".")
    try:
        data = _read_bytes(file)
        if ext == "pptx":
            from pptx import Presentation

            return len(Presentation(io.BytesIO(data)).slides)
        return len(PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return None


def delete_chunks(source_name, chat_id, user_id=DEFAULT_USER_ID):
    chunks = load_chunks(chat_id, user_id)
    kept = [c for c in chunks if c["source"] != source_name]
    save_chunks(chat_id, kept, user_id)
    return len(chunks) - len(kept)


def list_sources(chat_id, user_id=DEFAULT_USER_ID):
    counts = {}
    for c in load_chunks(chat_id, user_id):
        counts[c["source"]] = counts.get(c["source"], 0) + 1
    return counts


def delete_chat_data(chat_id, user_id=DEFAULT_USER_ID):
    shutil.rmtree(chat_dir(chat_id, user_id), ignore_errors=True)