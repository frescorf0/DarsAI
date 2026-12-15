import json
import math
import os
import threading
import time
from collections import OrderedDict

from step1_chunking import DEFAULT_USER_ID, chat_dir
from step2_embeddings import _index_stamp, db_path, get_embeddings

# عتبة التشابه الدلالي (بين 0.0 و 1.0) — 0.86 توازن جيد للأسئلة الدراسية
SIMILARITY_THRESHOLD = float(os.environ.get("DARSAI_SEM_CACHE_THRESHOLD", "0.86"))

# أقصى عدد أسئلة مخزنة لكل محادثة لتفادي تضخم الملف والذاكرة
MAX_CACHE_ENTRIES = int(os.environ.get("DARSAI_SEM_CACHE_MAX_ENTRIES", "150"))

# أقصى عدد من المحادثات المحتفظ بها في ذاكرة الوصول السريع
MAX_CACHED_CHATS = int(os.environ.get("DARSAI_SEM_CACHE_MAX_CHATS", "32"))

_mem_lock = threading.Lock()
_file_locks = {}  # (user_id, chat_id) -> threading.Lock
_mem_cache = OrderedDict()  # (user_id, chat_id) -> dict payload


def _get_file_lock(user_id: str, chat_id: str) -> threading.Lock:
    key = (user_id, chat_id)
    with _mem_lock:
        lock = _file_locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _file_locks[key] = lock
        return lock


def cache_file_path(chat_id: str, user_id: str = DEFAULT_USER_ID) -> str:
    return os.path.join(chat_dir(chat_id, user_id), "semantic_cache.json")


def normalize_query(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return -1.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b):
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    if norm_a <= 0.0 or norm_b <= 0.0:
        return -1.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _empty_payload(stamp) -> dict:
    return {
        "index_stamp": list(stamp) if stamp is not None else None,
        "entries": [],
        "stats": {
            "hits": 0,
            "misses": 0,
        },
    }


def _atomic_write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}.{threading.get_ident()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _load_payload(chat_id: str, user_id: str) -> dict:
    current_stamp = _index_stamp(db_path(chat_id, user_id))
    expected_stamp_list = list(current_stamp) if current_stamp is not None else None
    key = (user_id, chat_id)

    # 1. فحص الذاكرة أولاً
    with _mem_lock:
        cached = _mem_cache.get(key)
        if cached is not None:
            if cached.get("index_stamp") == expected_stamp_list:
                _mem_cache.move_to_end(key)
                return cached
            # بصمة الفهرس تغيرت: نعيد تهيئة الكاش
            fresh = _empty_payload(current_stamp)
            _mem_cache[key] = fresh
            _mem_cache.move_to_end(key)

    # 2. قراءة من ملف JSON على القرص
    fpath = cache_file_path(chat_id, user_id)
    payload = None
    if os.path.exists(fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict) and raw.get("index_stamp") == expected_stamp_list:
                entries = raw.get("entries")
                stats = raw.get("stats")
                payload = {
                    "index_stamp": expected_stamp_list,
                    "entries": entries if isinstance(entries, list) else [],
                    "stats": {
                        "hits": int(stats.get("hits", 0)) if isinstance(stats, dict) else 0,
                        "misses": int(stats.get("misses", 0)) if isinstance(stats, dict) else 0,
                    },
                }
        except (OSError, json.JSONDecodeError, ValueError):
            payload = None

    if payload is None:
        payload = _empty_payload(current_stamp)
        try:
            _atomic_write_json(fpath, payload)
        except OSError:
            pass

    with _mem_lock:
        _mem_cache[key] = payload
        _mem_cache.move_to_end(key)
        while len(_mem_cache) > MAX_CACHED_CHATS:
            _mem_cache.popitem(last=False)

    return payload


def invalidate_cache(chat_id: str, user_id: str = DEFAULT_USER_ID) -> None:
    lock = _get_file_lock(user_id, chat_id)
    with lock:
        current_stamp = _index_stamp(db_path(chat_id, user_id))
        fresh = _empty_payload(current_stamp)
        fpath = cache_file_path(chat_id, user_id)
        try:
            _atomic_write_json(fpath, fresh)
        except OSError:
            pass
        with _mem_lock:
            _mem_cache[(user_id, chat_id)] = fresh


def lookup_cache(
    chat_id: str,
    query: str,
    user_id: str = DEFAULT_USER_ID,
    threshold: float = SIMILARITY_THRESHOLD,
    scope_key: str = "",
) -> dict | None:
    clean_q = normalize_query(query)
    if not clean_q:
        return None

    norm_scope = (scope_key or "").strip()
    lock = _get_file_lock(user_id, chat_id)
    with lock:
        payload = _load_payload(chat_id, user_id)
        entries = [
            e for e in payload.get("entries", [])
            if (e.get("scope_key") or "").strip() == norm_scope
        ]
        if not entries:
            payload["stats"]["misses"] += 1
            try:
                _atomic_write_json(cache_file_path(chat_id, user_id), payload)
            except OSError:
                pass
            return None

        # تطابق نصي مباشر ضمن نفس المادة/النطاق
        for entry in entries:
            if normalize_query(entry.get("question", "")) == clean_q:
                entry["last_used_at"] = time.time()
                payload["stats"]["hits"] += 1
                try:
                    _atomic_write_json(cache_file_path(chat_id, user_id), payload)
                except OSError:
                    pass
                return {
                    "answer": entry.get("answer", ""),
                    "sources": entry.get("sources", []),
                    "module": entry.get("module"),
                    "matched_question": entry.get("question", ""),
                    "similarity": 1.0,
                }

        # مقارنة دلالية ضمن نفس المادة/النطاق
        query_vec = get_embeddings().embed_query(query)
        best_score = -1.0
        best_entry = None
        for entry in entries:
            vec = entry.get("embedding")
            if not isinstance(vec, list) or not vec:
                continue
            score = _cosine_similarity(query_vec, vec)
            if score > best_score:
                best_score = score
                best_entry = entry

        if best_entry is not None and best_score >= threshold:
            best_entry["last_used_at"] = time.time()
            payload["stats"]["hits"] += 1
            try:
                _atomic_write_json(cache_file_path(chat_id, user_id), payload)
            except OSError:
                pass
            return {
                "answer": best_entry.get("answer", ""),
                "sources": best_entry.get("sources", []),
                "module": best_entry.get("module"),
                "matched_question": best_entry.get("question", ""),
                "similarity": round(best_score, 4),
            }

        payload["stats"]["misses"] += 1
        try:
            _atomic_write_json(cache_file_path(chat_id, user_id), payload)
        except OSError:
            pass
        return None


def store_cache(
    chat_id: str,
    query: str,
    answer: str,
    sources: list | None = None,
    user_id: str = DEFAULT_USER_ID,
    scope_key: str = "",
    module: str | None = None,
) -> None:
    clean_q = normalize_query(query)
    if not clean_q or not (answer or "").strip():
        return

    norm_scope = (scope_key or "").strip()
    lock = _get_file_lock(user_id, chat_id)
    with lock:
        payload = _load_payload(chat_id, user_id)
        query_vec = get_embeddings().embed_query(query)
        now = time.time()
        entries = payload.get("entries", [])

        replaced = False
        for entry in entries:
            if (
                normalize_query(entry.get("question", "")) == clean_q
                and (entry.get("scope_key") or "").strip() == norm_scope
            ):
                entry["question"] = query
                entry["scope_key"] = norm_scope
                entry["module"] = module
                entry["embedding"] = query_vec
                entry["answer"] = answer
                entry["sources"] = sources or []
                entry["updated_at"] = now
                entry["last_used_at"] = now
                replaced = True
                break

        if not replaced:
            entries.append(
                {
                    "question": query,
                    "scope_key": norm_scope,
                    "module": module,
                    "embedding": query_vec,
                    "answer": answer,
                    "sources": sources or [],
                    "created_at": now,
                    "last_used_at": now,
                }
            )

        if len(entries) > MAX_CACHE_ENTRIES:
            entries.sort(key=lambda item: item.get("last_used_at", item.get("created_at", 0.0)))
            payload["entries"] = entries[-MAX_CACHE_ENTRIES:]

        try:
            _atomic_write_json(cache_file_path(chat_id, user_id), payload)
        except OSError:
            pass


def cache_stats(chat_id: str, user_id: str = DEFAULT_USER_ID) -> dict:
    lock = _get_file_lock(user_id, chat_id)
    with lock:
        payload = _load_payload(chat_id, user_id)
        hits = payload["stats"]["hits"]
        misses = payload["stats"]["misses"]
        total = hits + misses
        hit_rate = (hits / total) if total > 0 else 0.0
        return {
            "entries_count": len(payload.get("entries", [])),
            "hits": hits,
            "misses": misses,
            "hit_rate": round(hit_rate, 4),
            "file_path": cache_file_path(chat_id, user_id),
        }