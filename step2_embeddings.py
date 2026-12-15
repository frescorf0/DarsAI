import os
import shutil
import threading
from collections import OrderedDict
from functools import lru_cache

from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from step1_chunking import DEFAULT_USER_ID, chat_dir, load_chunks

base_dir = os.path.dirname(os.path.abspath(__file__))
model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# أقصى عدد فهارس تبقى محمّلة في الذاكرة (فهرس لكل محادثة). يمكن تغييره بمتغير بيئة.
INDEX_CACHE_SIZE = int(os.environ.get("DARSAI_INDEX_CACHE", "32"))

_emb_lock = threading.Lock()
_index_lock = threading.Lock()
_index_cache = OrderedDict()  # (user_id, chat_id) -> (stamp, vector_store)
_key_locks = {}  # (user_id, chat_id) -> Lock لتحميل فهرس واحد مرة واحدة فقط


def _heavy_import():
    # استيراد المكتبات الثقيلة داخل قفل واحد وفي خيط واحد كل مرة: يمنع تعارض الخيوط
    # (_DeadlockError) دون أن يبطئ فتح الصفحة، لأنه لا يحدث عند تشغيل الملف
    import torch  # noqa: F401
    import sentence_transformers  # noqa: F401


@lru_cache(maxsize=1)
def _build_embeddings():
    # النموذج محفوظ على جهازك بعد أول تحميل: نحاول القراءة المحلية فقط لتفادي اتصالات HF Hub
    try:
        return HuggingFaceEmbeddings(
            model_name=model_name, model_kwargs={"local_files_only": True}
        )
    except Exception:
        return HuggingFaceEmbeddings(model_name=model_name)


def get_embeddings():
    with _emb_lock:
        _heavy_import()
        return _build_embeddings()


def db_path(chat_id, user_id=DEFAULT_USER_ID):
    return os.path.join(chat_dir(chat_id, user_id), "vector_store")


def _index_stamp(path):
    """بصمة الفهرس على القرص: تتغير عند إعادة بنائه فيُحمَّل من جديد."""
    f = os.path.join(path, "index.faiss")
    try:
        return (os.path.getmtime(f), os.path.getsize(f))
    except OSError:
        return None


def invalidate_index(chat_id, user_id=DEFAULT_USER_ID):
    with _index_lock:
        _index_cache.pop((user_id, chat_id), None)


def build_index(chat_id, user_id=DEFAULT_USER_ID):
    chunks = load_chunks(chat_id, user_id)
    path = db_path(chat_id, user_id)
    if not chunks:
        if os.path.exists(path):
            shutil.rmtree(path, ignore_errors=True)
        invalidate_index(chat_id, user_id)
        return 0
    texts = [chunk["text"] for chunk in chunks]
    metadatas = [
        {"source": chunk["source"], "page_number": chunk["page_number"]}
        for chunk in chunks
    ]
    vector_store = FAISS.from_texts(
        texts=texts,
        embedding=get_embeddings(),
        metadatas=metadatas,
    )
    vector_store.save_local(path)
    invalidate_index(chat_id, user_id)
    return len(chunks)


def load_index(chat_id, user_id=DEFAULT_USER_ID):
    path = db_path(chat_id, user_id)
    stamp = _index_stamp(path)
    key = (user_id, chat_id)
    if stamp is None:
        invalidate_index(chat_id, user_id)
        return None

    with _index_lock:
        hit = _index_cache.get(key)
        if hit and hit[0] == stamp:
            _index_cache.move_to_end(key)
            return hit[1]
        key_lock = _key_locks.setdefault(key, threading.Lock())

    # قفل لكل فهرس: إن طلبه عدة مستخدمين معاً يُحمَّل مرة واحدة والبقية تنتظر
    with key_lock:
        with _index_lock:
            hit = _index_cache.get(key)
            if hit and hit[0] == stamp:
                _index_cache.move_to_end(key)
                return hit[1]
        store = FAISS.load_local(
            path,
            get_embeddings(),
            allow_dangerous_deserialization=True,
        )
        with _index_lock:
            _index_cache[key] = (stamp, store)
            _index_cache.move_to_end(key)
            while len(_index_cache) > INDEX_CACHE_SIZE:
                old_key, _ = _index_cache.popitem(last=False)
                _key_locks.pop(old_key, None)
        return store


_warm_started = False


def warmup(chat_id=None, user_id=DEFAULT_USER_ID):
    """يحمّل النموذج (وفهرساً اختيارياً) في خيط خلفي مرة واحدة،
    فلا ينتظر المستخدم الأول عند أول سؤال."""
    global _warm_started
    with _index_lock:
        if _warm_started:
            return
        _warm_started = True

    def _run():
        try:
            get_embeddings()
            if chat_id:
                load_index(chat_id, user_id)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def migrate_legacy(chat_id, user_id=DEFAULT_USER_ID):
    old_chunks = os.path.join(base_dir, "data", "chunks.json")
    old_db = os.path.join(base_dir, "data", "vector_store")
    if not os.path.exists(old_chunks) and not os.path.exists(old_db):
        return False
    target = chat_dir(chat_id, user_id)
    os.makedirs(target, exist_ok=True)
    new_chunks = os.path.join(target, "chunks.json")
    new_db = db_path(chat_id, user_id)
    if os.path.exists(old_chunks) and not os.path.exists(new_chunks):
        shutil.move(old_chunks, new_chunks)
    if os.path.exists(old_db) and not os.path.exists(new_db):
        shutil.move(old_db, new_db)
    return True