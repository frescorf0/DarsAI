import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import threading
import time
import uuid

import streamlit as st
import streamlit.components.v1 as components

from step1_chunking import DEFAULT_USER_ID
from track_manager import MODE_AUTO, TRACK_CS_SE_Y3, TRACK_OTHER

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OWNER_UID = "owner"

# اسم الدخول السري للمالك: يُضبط من البيئة ولا يُكتب في الكود (الكود سيكون على GitHub).
OWNER_LOGIN_NAME = (os.environ.get("DARSAI_OWNER_LOGIN_NAME") or "").strip().lower()
OWNER_PASSWORD = os.environ.get("DARSAI_OWNER_PASSWORD", "")
OWNER_COOKIE = "darsai_owner"

PRO_TOKEN = os.environ.get("DARSAI_PRO_TOKEN", "")
if PRO_TOKEN and len(PRO_TOKEN) < 16:
    print("[DarsAI] DARSAI_PRO_TOKEN قصير (أقل من 16 حرفاً): تم تعطيل الرابط الخاص.")
    PRO_TOKEN = ""
PRO_COOKIE = "darsai_pro"

OWNER_MAX_FAILS = 5
OWNER_FAIL_WINDOW = 600
OWNER_LOCK_SECONDS = 300
OWNER_COOKIE_DAYS = 30

# معرّفات المستخدمين التي يصدرها السيرفر فقط: u_ + 12 حرفاً أو أكثر.
# أي معرّف آخر (track_*, owner, temp_*, default_user, أو اختراع من المهاجم) يُرفض.
_UID_RE = re.compile(r"^u_[A-Za-z0-9_-]{12,64}$")

# السماح بـ ?uid= في الرابط معطّل افتراضياً: الرابط يتسرب في السجل والمشاركة.
ALLOW_URL_UID = os.environ.get("DARSAI_ALLOW_URL_UID", "0").strip() == "1"


def _is_production():
    return (os.environ.get("DARSAI_ENV") or "").strip().lower() == "production"


def cookie_flags(max_age):
    """خصائص الكوكي. Secure افتراضياً (HTTPS)؛ اضبط DARSAI_COOKIE_SECURE=0 للتجربة المحلية على http."""
    flags = f"max-age={int(max_age)}; path=/; SameSite=Lax"
    if (os.environ.get("DARSAI_COOKIE_SECURE", "1").strip() != "0"):
        flags += "; Secure"
    return flags


def client_ip():
    """عنوان العميل خلف reverse proxy (آخر قيمة يضيفها البروكسي الموثوق)."""
    if os.environ.get("DARSAI_BEHIND_PROXY", "1").strip() == "1":
        try:
            xff = st.context.headers.get("X-Forwarded-For", "") or ""
        except Exception:
            xff = ""
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-1][:64]
    return "direct"


def new_user_uid():
    return f"u_{secrets.token_urlsafe(16)}"


def restore_owner_legacy_data():
    owner_root = os.path.join(BASE_DIR, "data", "users", OWNER_UID)
    owner_chats_file = os.path.join(owner_root, "chats.json")
    old_chats_file = os.path.join(BASE_DIR, "data", "chats.json")

    if os.path.exists(old_chats_file) and not os.path.exists(owner_chats_file):
        os.makedirs(owner_root, exist_ok=True)
        shutil.move(old_chats_file, owner_chats_file)

    old_chats_dir = os.path.join(BASE_DIR, "data", "chats")
    owner_chats_dir = os.path.join(owner_root, "chats")
    if os.path.isdir(old_chats_dir):
        os.makedirs(owner_chats_dir, exist_ok=True)
        for entry in os.listdir(old_chats_dir):
            src = os.path.join(old_chats_dir, entry)
            dst = os.path.join(owner_chats_dir, entry)
            if not os.path.exists(dst):
                shutil.move(src, dst)


def is_local_request():
    """وضع التطوير المحلي: كل زائر = المالك. ممنوع في الإنتاج."""
    flag = (os.environ.get("DARSAI_OWNER") or "").strip()
    if flag != "1":
        return False
    if _is_production():
        print("[DarsAI] DARSAI_OWNER=1 تم تجاهله لأن DARSAI_ENV=production.")
        return False
    return True


def _valid_uid(raw):
    if raw and isinstance(raw, str) and _UID_RE.match(raw):
        return raw
    return None


def get_cookie_uid():
    try:
        raw = st.context.cookies.get("darsai_uid")
    except Exception:
        return None
    return _valid_uid(raw)


def remember_uid(uid):
    if _valid_uid(uid) is None:
        return
    if st.session_state.get("cookie_uid") == uid:
        return
    st.session_state["cookie_uid"] = uid
    components.html(
        f"""
        <script>
        window.parent.document.cookie =
            "darsai_uid={uid}; {cookie_flags(31536000)}";
        </script>
        """,
        height=0,
    )


# ── حماية محاولات الدخول (لكل عنوان IP على حدة) ──
@st.cache_resource
def _owner_guard():
    return {"mutex": threading.Lock(), "state": {}}


def _sign(secret, label, exp):
    return hmac.new(
        secret.encode("utf-8"), f"{label}:{exp}".encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _make_token(secret, label):
    exp = int(time.time()) + OWNER_COOKIE_DAYS * 86400
    return f"{exp}.{_sign(secret, label, exp)}"


def _token_valid(token, secret, label):
    if not token or not secret:
        return False
    try:
        exp_s, sig = str(token).split(".", 1)
        exp = int(exp_s)
    except ValueError:
        return False
    if exp < time.time():
        return False
    return hmac.compare_digest(sig, _sign(secret, label, exp))


def owner_token():
    return _make_token(OWNER_PASSWORD, "darsai-owner-v2")


def pro_cookie_value():
    return _make_token(PRO_TOKEN, "darsai-pro-v2")


def is_owner_login_name(name):
    return (
        bool(OWNER_PASSWORD)
        and bool(OWNER_LOGIN_NAME)
        and (name or "").strip().lower() == OWNER_LOGIN_NAME
    )


def _check_secret(kind, entered, secret):
    guard = _owner_guard()
    now = time.time()
    key = (kind, client_ip())
    with guard["mutex"]:
        state = guard["state"]
        if len(state) > 2000:
            for k in [k for k, v in state.items() if now >= v["lock_until"] and not v["fails"]]:
                state.pop(k, None)
        g = state.setdefault(key, {"fails": [], "lock_until": 0.0})
        if now < g["lock_until"]:
            return "locked", int(g["lock_until"] - now) + 1
        g["fails"] = [t for t in g["fails"] if now - t < OWNER_FAIL_WINDOW]
        if secret and hmac.compare_digest((entered or "").encode("utf-8"), secret.encode("utf-8")):
            g["fails"].clear()
            return "ok", 0
        g["fails"].append(now)
        if len(g["fails"]) >= OWNER_MAX_FAILS:
            g["lock_until"] = now + OWNER_LOCK_SECONDS
            g["fails"].clear()
            return "locked", OWNER_LOCK_SECONDS
        return "bad", OWNER_MAX_FAILS - len(g["fails"])


def try_owner_password(entered):
    return _check_secret("pw", entered, OWNER_PASSWORD)


def _pro_link_valid():
    if not PRO_TOKEN:
        return False
    raw = st.query_params.get("pro")
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    if not raw:
        return False
    status, _n = _check_secret("pro", str(raw), PRO_TOKEN)
    try:
        del st.query_params["pro"]
    except Exception:
        pass
    return status == "ok"


def owner_session_valid():
    if not (OWNER_PASSWORD or PRO_TOKEN):
        return False
    if _pro_link_valid():
        st.session_state["owner_unlocked"] = True
        st.session_state.pop("owner_logged_out", None)
        st.session_state["set_pro_cookie"] = True
        return True
    if st.session_state.get("owner_logged_out"):
        return False
    if st.session_state.get("owner_unlocked"):
        return True
    try:
        cookies = st.context.cookies
        owner_tok = cookies.get(OWNER_COOKIE)
        pro_tok = cookies.get(PRO_COOKIE)
    except Exception:
        owner_tok = pro_tok = None
    if (
        OWNER_PASSWORD and _token_valid(owner_tok, OWNER_PASSWORD, "darsai-owner-v2")
    ) or (
        PRO_TOKEN and _token_valid(pro_tok, PRO_TOKEN, "darsai-pro-v2")
    ):
        st.session_state["owner_unlocked"] = True
        return True
    return False


def get_user_id():
    if owner_session_valid():
        st.session_state["is_persisted_user"] = True
        return OWNER_UID

    if ALLOW_URL_UID:
        raw_uid = st.query_params.get("uid")
        if isinstance(raw_uid, list):
            raw_uid = raw_uid[0] if raw_uid else None
        safe_uid = _valid_uid(raw_uid)
        if safe_uid:
            st.session_state["is_persisted_user"] = True
            return safe_uid

    if is_local_request():
        st.session_state["is_persisted_user"] = True
        return OWNER_UID

    cookie_uid = get_cookie_uid()
    if cookie_uid:
        st.session_state["is_persisted_user"] = True
        return cookie_uid

    if "temp_uid" not in st.session_state:
        st.session_state["temp_uid"] = f"temp_{uuid.uuid4().hex[:12]}"
    st.session_state.setdefault("is_persisted_user", False)
    return st.session_state["temp_uid"]


def user_chats_path(uid):
    return os.path.join(BASE_DIR, "data", "users", uid, "chats.json")


def new_chat(title="محادثة جديدة"):
    return {
        "id": f"chat_{uuid.uuid4().hex[:8]}",
        "title": title,
        "module_mode": MODE_AUTO,
        "messages": [],
    }


def _default_chats_state():
    first = new_chat()
    return {
        "onboarding_done": False,
        "major": TRACK_OTHER,
        "display_name": "",
        "active_chat_id": first["id"],
        "chats": [first],
    }


def save_chats(uid, data):
    path = user_chats_path(uid)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        os.replace(tmp_path, path)
    except PermissionError:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def load_chats(uid):
    path = user_chats_path(uid)
    if not os.path.exists(path):
        return _default_chats_state()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not data.get("chats"):
            return _default_chats_state()
        data.setdefault("onboarding_done", True)
        if data.get("major") not in (TRACK_CS_SE_Y3, TRACK_OTHER):
            data["major"] = TRACK_OTHER
        data.setdefault("display_name", "")
        for chat in data["chats"]:
            chat.setdefault("id", f"chat_{uuid.uuid4().hex[:8]}")
            chat.setdefault("title", "محادثة جديدة")
            chat.setdefault("module_mode", MODE_AUTO)
            chat.setdefault("messages", [])
        if not any(c["id"] == data.get("active_chat_id") for c in data["chats"]):
            data["active_chat_id"] = data["chats"][0]["id"]
        return data
    except Exception:
        return _default_chats_state()


def persist_user_session(current_uid, data):
    uid_to_save = current_uid
    if not st.session_state.get("is_persisted_user") or str(current_uid).startswith("temp_"):
        uid_to_save = new_user_uid()
        st.session_state["temp_uid"] = uid_to_save
        st.session_state["current_uid"] = uid_to_save
        st.session_state["is_persisted_user"] = True
    save_chats(uid_to_save, data)
    return uid_to_save


def get_active_chat(data):
    for chat in data["chats"]:
        if chat["id"] == data["active_chat_id"]:
            return chat
    data["active_chat_id"] = data["chats"][0]["id"]
    return data["chats"][0]
