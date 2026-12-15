"""حدود الاستهلاك: تحمي مفتاح Gemini من الاستنزاف.

العدّادات تُحفظ في data/quota.json (يوم UTC واحد)، وكل الحدود تُضبط من متغيرات البيئة.
الحصة تُحسب لكل مستخدم ولكل IP وللموقع كله، فتفشل حيلة إنشاء هويات جديدة لتجاوز حد المستخدم.
"""

import json
import os
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUOTA_PATH = os.path.join(BASE_DIR, "data", "quota.json")


def _int_env(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


MAX_QUESTION_CHARS = _int_env("DARSAI_MAX_QUESTION_CHARS", 1500)
DAILY_QUESTIONS_PER_USER = _int_env("DARSAI_DAILY_PER_USER", 40)
DAILY_QUESTIONS_PER_IP = _int_env("DARSAI_DAILY_PER_IP", 120)
DAILY_QUESTIONS_GLOBAL = _int_env("DARSAI_DAILY_GLOBAL", 1500)
MAX_CHATS_PER_USER = _int_env("DARSAI_MAX_CHATS", 20)
MAX_PDF_PAGES = _int_env("DARSAI_MAX_PAGES", 150)
MAX_DISPLAY_NAME_CHARS = 40

_lock = threading.Lock()


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime())


def _load():
    try:
        with open(QUOTA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("day") == _today():
            data.setdefault("users", {})
            data.setdefault("ips", {})
            data.setdefault("total", 0)
            return data
    except (OSError, ValueError):
        pass
    return {"day": _today(), "users": {}, "ips": {}, "total": 0}


def _save(data):
    os.makedirs(os.path.dirname(QUOTA_PATH), exist_ok=True)
    tmp = f"{QUOTA_PATH}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, QUOTA_PATH)


def consume_question(uid, ip):
    """يستهلك سؤالاً واحداً. يُرجع None إن سُمح، وإلا سبب الرفض: 'global' أو 'ip' أو 'user'."""
    uid = str(uid)
    ip = str(ip)
    with _lock:
        data = _load()
        if data["total"] >= DAILY_QUESTIONS_GLOBAL:
            return "global"
        if data["ips"].get(ip, 0) >= DAILY_QUESTIONS_PER_IP:
            return "ip"
        if uid != "owner" and data["users"].get(uid, 0) >= DAILY_QUESTIONS_PER_USER:
            return "user"
        data["total"] += 1
        data["ips"][ip] = data["ips"].get(ip, 0) + 1
        data["users"][uid] = data["users"].get(uid, 0) + 1
        try:
            _save(data)
        except OSError:
            pass
        return None
