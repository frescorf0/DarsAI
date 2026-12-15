import io
import os
import re

from reranker import rerank_docs
from step1_chunking import chunk_document, delete_chunks, list_sources
from step2_embeddings import build_index
from step3_retrieval import retrieve

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SUPPORTED_EXT = (".pdf", ".pptx")
TRACK_CS_SE_Y3 = "cs_se_y3"
TRACK_OTHER = "other"
SHARED_TRACK_CHAT_ID = f"track_{TRACK_CS_SE_Y3}"

MODE_AUTO = "auto"
MODE_ALL = "all"
GENERAL_MODULE = "GENERAL"

DEFAULT_MODULE_ALIASES = {
    "GL": ["gl", "هندسة برمجيات", "هندسة البرمجيات", "genie logiciel", "software engineering"],
    "BDD": ["bdd", "قواعد بيانات", "قواعد البيانات", "base de donnees", "base de données", "databases"],
    "RESEAUX": ["reseaux", "réseaux", "شبكات", "الشبكات", "networks"],
    "SE": ["se", "نظام تشغيل", "نظام التشغيل", "انظمة التشغيل", "operating system"],
    "IA": ["ia", "ذكاء اصطناعي", "الذكاء الاصطناعي", "intelligence artificielle", "ai"],
    "ALGO": ["algo", "خوارزميات", "الخوارزميات", "algorithms"],
    "COMPIL": ["compil", "مترجمات", "المترجمات", "compilation", "compiler"],
    "WEB": ["web", "تطوير ويب", "الويب", "web development"],
}


class _DiskFileWrapper(io.BytesIO):
    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        super().__init__(data)
        self.name = os.path.basename(path)
        self.size = len(data)


def track_pdfs_dir(track_id=TRACK_CS_SE_Y3):
    return os.path.join(BASE_DIR, "data", "tracks", track_id, "pdfs")


def sanitize_module_name(name):
    cleaned = re.sub(r"[^A-Za-z0-9_\-\u0600-\u06FF]", "_", (name or "").strip())
    cleaned = cleaned.strip("_")
    return cleaned.upper() if cleaned else GENERAL_MODULE


def track_module_dir(module_name, track_id=TRACK_CS_SE_Y3):
    safe_mod = sanitize_module_name(module_name)
    return os.path.join(track_pdfs_dir(track_id), safe_mod)


def ensure_shared_track_dir(track_id=TRACK_CS_SE_Y3):
    pdfs_dir = track_pdfs_dir(track_id)
    os.makedirs(pdfs_dir, exist_ok=True)
    return pdfs_dir


def list_track_modules(track_id=TRACK_CS_SE_Y3):
    pdfs_dir = ensure_shared_track_dir(track_id)
    modules = []
    for entry in sorted(os.listdir(pdfs_dir)):
        full_path = os.path.join(pdfs_dir, entry)
        if os.path.isdir(full_path):
            modules.append(entry)
    return modules


def get_track_file_module_map(track_id=TRACK_CS_SE_Y3):
    pdfs_dir = ensure_shared_track_dir(track_id)
    mapping = {}

    for entry in sorted(os.listdir(pdfs_dir)):
        full_path = os.path.join(pdfs_dir, entry)
        if os.path.isfile(full_path) and entry.lower().endswith(SUPPORTED_EXT):
            mapping[entry] = GENERAL_MODULE
        elif os.path.isdir(full_path):
            mod_name = entry
            for fname in sorted(os.listdir(full_path)):
                fpath = os.path.join(full_path, fname)
                if os.path.isfile(fpath) and fname.lower().endswith(SUPPORTED_EXT):
                    mapping[fname] = mod_name

    return mapping


def get_grouped_track_files(track_id=TRACK_CS_SE_Y3):
    pdfs_dir = ensure_shared_track_dir(track_id)
    grouped = {}

    root_pdfs = [
        f for f in sorted(os.listdir(pdfs_dir))
        if os.path.isfile(os.path.join(pdfs_dir, f)) and f.lower().endswith(SUPPORTED_EXT)
    ]
    if root_pdfs:
        grouped[GENERAL_MODULE] = [(f, os.path.join(pdfs_dir, f)) for f in root_pdfs]

    for entry in sorted(os.listdir(pdfs_dir)):
        mod_path = os.path.join(pdfs_dir, entry)
        if os.path.isdir(mod_path):
            mod_pdfs = [
                f for f in sorted(os.listdir(mod_path))
                if os.path.isfile(os.path.join(mod_path, f)) and f.lower().endswith(SUPPORTED_EXT)
            ]
            grouped[entry] = [(f, os.path.join(mod_path, f)) for f in mod_pdfs]

    return grouped


def list_shared_track_sources(track_id=TRACK_CS_SE_Y3):
    ensure_shared_track_dir(track_id)
    return list_sources(SHARED_TRACK_CHAT_ID, f"track_{track_id}")


def sync_and_rebuild_track_index(track_id=TRACK_CS_SE_Y3, uploaded_files=None, target_module=None):
    ensure_shared_track_dir(track_id)
    track_user_id = f"track_{track_id}"
    force_names = set()

    if uploaded_files:
        mod_folder = track_module_dir(target_module or GENERAL_MODULE, track_id)
        os.makedirs(mod_folder, exist_ok=True)
        for up in uploaded_files:
            safe_name = os.path.basename(up.name)
            dest_path = os.path.join(mod_folder, safe_name)
            with open(dest_path, "wb") as f:
                f.write(up.getvalue())
            force_names.add(safe_name)

    grouped = get_grouped_track_files(track_id)
    on_disk = {
        fname: full_path
        for files_list in grouped.values()
        for fname, full_path in files_list
    }
    indexed = set(list_sources(SHARED_TRACK_CHAT_ID, track_user_id).keys())
    changed = False

    for gone in indexed - set(on_disk):
        delete_chunks(gone, SHARED_TRACK_CHAT_ID, track_user_id)
        changed = True

    indexed_count = 0
    for fname, full_path in on_disk.items():
        if fname in indexed and fname not in force_names:
            indexed_count += 1
            continue
        wrapper = _DiskFileWrapper(full_path)
        n = chunk_document(wrapper, fname, SHARED_TRACK_CHAT_ID, track_user_id)
        if n:
            indexed_count += 1
            changed = True

    if changed:
        build_index(SHARED_TRACK_CHAT_ID, track_user_id)

    return len(on_disk), indexed_count


def delete_shared_track_source(filename, module_name=None, track_id=TRACK_CS_SE_Y3):
    pdfs_dir = ensure_shared_track_dir(track_id)
    safe_name = os.path.basename(filename)

    if module_name:
        candidate = os.path.join(pdfs_dir, module_name, safe_name)
        if os.path.exists(candidate):
            os.remove(candidate)
    else:
        for root, _dirs, files in os.walk(pdfs_dir):
            if safe_name in files:
                target = os.path.join(root, safe_name)
                if os.path.exists(target):
                    os.remove(target)

    sync_and_rebuild_track_index(track_id)


def _doc_source_and_module(doc, file_module_map):
    meta = getattr(doc, "metadata", None) or {}
    source = (
        meta.get("source")
        or meta.get("file_name")
        or meta.get("filename")
        or ""
    )
    source_name = os.path.basename(str(source))
    mod = meta.get("module") or file_module_map.get(source_name) or GENERAL_MODULE
    return source_name, str(mod)


def _normalize_ar_text(text):
    text = (text or "").lower()
    text = re.sub(r"[إأآا]", "ا", text)
    text = re.sub(r"ى", "ي", text)
    text = re.sub(r"ة", "ه", text)
    return text


def detect_module_from_question(question, available_modules):
    if not question or not available_modules:
        return None

    norm_q = _normalize_ar_text(question)
    tokens = set(re.findall(r"[a-z0-9_\u0600-\u06ff]+", norm_q))
    matched = []

    for mod in available_modules:
        mod_upper = mod.upper()
        aliases = set(DEFAULT_MODULE_ALIASES.get(mod_upper, []))
        aliases.add(mod.lower())
        aliases.add(mod_upper.lower())

        found = False
        for alias in aliases:
            norm_alias = _normalize_ar_text(alias).strip()
            if not norm_alias:
                continue
            if " " in norm_alias:
                if norm_alias in norm_q:
                    found = True
                    break
            else:
                if len(norm_alias) <= 3:
                    if norm_alias in tokens:
                        found = True
                        break
                else:
                    if norm_alias in norm_q:
                        found = True
                        break
        if found:
            matched.append(mod)

    if len(matched) == 1:
        return matched[0]
    return None


def resolve_and_filter_docs(question, docs, selected_mode, file_module_map):
    if not docs:
        return [], None

    available_modules = sorted(
        {m for m in file_module_map.values() if m and m != GENERAL_MODULE}
    )

    if selected_mode == MODE_ALL:
        return docs, None

    if selected_mode and selected_mode != MODE_AUTO:
        target_mod = selected_mode
        filtered = [
            d for d in docs
            if _doc_source_and_module(d, file_module_map)[1] == target_mod
        ]
        # لا نرجع مقاطع من مواد أخرى تحت شارة المادة المختارة
        return filtered, target_mod

    detected_mod = detect_module_from_question(question, available_modules)
    if detected_mod:
        filtered = [
            d for d in docs
            if _doc_source_and_module(d, file_module_map)[1] == detected_mod
        ]
        if filtered:
            return filtered, detected_mod

    return docs, None


def retrieve_for_user(question, chat_id, uid, major, selected_mode=MODE_AUTO, k=6):
    user_docs = retrieve(question, chat_id, k=(k * 3), user_id=uid) or []
    track_docs = []
    file_module_map = {}
    narrowed = selected_mode not in (MODE_ALL, MODE_AUTO, None)

    if major == TRACK_CS_SE_Y3:
        file_module_map = get_track_file_module_map(TRACK_CS_SE_Y3)
        raw_k = (k * 12) if narrowed else (k * 3)
        track_docs = retrieve(
            question,
            SHARED_TRACK_CHAT_ID,
            k=raw_k,
            user_id=f"track_{TRACK_CS_SE_Y3}",
        ) or []

    combined_docs = track_docs + user_docs
    filtered_docs, active_module = resolve_and_filter_docs(
        question, combined_docs, selected_mode, file_module_map
    )
    if filtered_docs:
        try:
            filtered_docs = rerank_docs(question, filtered_docs, top_n=k)
        except Exception:
            filtered_docs = filtered_docs[:k]
    return filtered_docs, active_module


def has_any_searchable_docs(chat_id, uid, major):
    if list_sources(chat_id, uid):
        return True
    if major == TRACK_CS_SE_Y3 and list_shared_track_sources(TRACK_CS_SE_Y3):
        return True
    return False