import html
import logging
import os
import random
import re
import threading
import time

import streamlit as st
import streamlit.components.v1 as components

from auth_session import (
    OWNER_COOKIE,
    OWNER_PASSWORD,
    OWNER_UID,
    PRO_COOKIE,
    PRO_TOKEN,
    client_ip,
    cookie_flags,
    get_active_chat,
    get_user_id,
    is_local_request,
    is_owner_login_name,
    load_chats,
    new_chat,
    owner_session_valid,
    owner_token,
    persist_user_session,
    pro_cookie_value,
    remember_uid,
    restore_owner_legacy_data,
    save_chats,
    try_owner_password,
)
from i18n import SUPPORTED_LANGS, detect_browser_lang, tr as _tr
from quota import (
    MAX_CHATS_PER_USER,
    MAX_DISPLAY_NAME_CHARS,
    MAX_PDF_PAGES,
    MAX_QUESTION_CHARS,
    consume_question,
)
from semantic_cache import invalidate_cache, lookup_cache
from step1_chunking import (
    DEFAULT_USER_ID,
    chunk_document,
    count_document_pages,
    delete_chat_data,
    delete_chunks,
    list_sources,
)
from step2_embeddings import build_index, warmup
from step3_retrieval import unique_sources
from step4_rag_pipeline import MODELS, stream_answer
from title_generator import generate_title
from track_manager import (
    MODE_ALL,
    MODE_AUTO,
    SHARED_TRACK_CHAT_ID,
    TRACK_CS_SE_Y3,
    TRACK_OTHER,
    delete_shared_track_source,
    ensure_shared_track_dir,
    get_grouped_track_files,
    has_any_searchable_docs,
    list_shared_track_sources,
    list_track_modules,
    retrieve_for_user,
    sanitize_module_name,
    sync_and_rebuild_track_index,
)
from ui_styles import (
    enable_hero_scroll_effect,
    enable_scroll_on_enter,
    inject_styles,
    scroll_to_answer,
)

st.set_page_config(page_title="DarsAI", page_icon="📚", layout="centered")

log = logging.getLogger("darsai")

LANG_COOKIE = "darsai_lang"
ENABLE_AI_TITLE = True
MAX_FILES_PER_CHAT = 4
MAX_FILE_SIZE_MB = 15

SUMMARY_KEYWORDS = (
    "لخّص", "لخص", "ملخص", "محاور", "أهم النقاط",
    "summarize", "summarise", "summary", "key points", "main points",
    "résume", "résumé", "synthèse",
)
NO_ANSWER = "لا أعرف بناءً على محتوى الملف"
NO_ANSWER_MARKERS = (
    NO_ANSWER,
    "i don't know based on the content",
    "i do not know based on the content",
    "i don't know based on the file",
)
DEFAULT_TITLES = ("محادثة جديدة", "New chat")


def _current_lang():
    chosen = st.session_state.get("lang")
    if chosen in SUPPORTED_LANGS:
        return chosen
    cookie = None
    try:
        cookie = st.context.cookies.get(LANG_COOKIE)
    except Exception:
        pass
    if cookie in SUPPORTED_LANGS:
        lang = cookie
    else:
        try:
            header = st.context.headers.get("Accept-Language", "")
        except Exception:
            header = ""
        lang = detect_browser_lang(header)
    st.session_state["lang"] = lang
    return lang


LANG = _current_lang()


def T(key, **kwargs):
    return _tr(key, LANG, **kwargs)


def toggle_lang():
    st.session_state["lang"] = "en" if st.session_state.get("lang") == "ar" else "ar"
    st.session_state["set_lang_cookie"] = True


def track_labels():
    return {
        TRACK_CS_SE_Y3: T("track_cs"),
        TRACK_OTHER: T("track_other"),
    }


def examples_list():
    return [T("example_1"), T("example_2"), T("example_3")]


def typing_html():
    return (
        '<div class="typing-box">'
        '<div class="typing"><span></span><span></span><span></span></div>'
        f'<span class="think-text">{T("thinking")}</span>'
        "</div>"
    )


def is_no_answer(text):
    low = (text or "").lower()
    return any(m.lower() in low for m in NO_ANSWER_MARKERS)


def display_title(title):
    return T("new_chat") if title in DEFAULT_TITLES else title


def _normalize_cached_sources(raw_sources):
    out = []
    for item in raw_sources or []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append((item[0], item[1]))
        elif isinstance(item, dict) and "source" in item:
            out.append((item.get("source"), item.get("page", "")))
    return out


@st.cache_resource
def get_api_semaphore():
    return threading.Semaphore(3)


inject_styles(LANG)
enable_scroll_on_enter()

restore_owner_legacy_data()
ensure_shared_track_dir(TRACK_CS_SE_Y3)
warmup(SHARED_TRACK_CHAT_ID, f"track_{TRACK_CS_SE_Y3}")

_lang_left, _lang_right = st.columns([5, 1])
with _lang_right:
    st.button(T("lang_switch"), key="lang_toggle", on_click=toggle_lang, use_container_width=True)

st.markdown(
    """
    <div class="hero">
        <div class="sparks"><i></i><i></i><i></i><i></i><i></i><i></i></div>
        <h1><span class="logo-emoji">📚</span> <span class="logo-text">DarsAI</span></h1>
        <p>__TAGLINE__</p>
        <div class="hero-line"></div>
    </div>
    """.replace("__TAGLINE__", T("app_tagline")),
    unsafe_allow_html=True,
)

enable_hero_scroll_effect(T("back_to_top"))


def clean_math_artifacts(text):
    return re.sub(r"(?m)^\s*-\s*([A-Za-z0-9_]+)\s*\n\s*-\s*\1\s*\.?\s*$", r"\1.", text or "")


def stream_with_retry(
    question,
    docs,
    history="",
    rounds=2,
    stop_flag=None,
    chat_id=None,
    user_id=DEFAULT_USER_ID,
    use_cache=True,
    cache_meta=None,
):
    last_err = None
    for _ in range(rounds):
        for model in MODELS:
            started = False
            try:
                for piece in stream_answer(
                    question,
                    docs,
                    model=model,
                    history=history,
                    chat_id=chat_id,
                    user_id=user_id,
                    use_cache=use_cache,
                    cache_meta=cache_meta,
                ):
                    if stop_flag and stop_flag.is_set():
                        return
                    started = True
                    yield piece
                return
            except Exception as e:
                last_err = e
                msg = str(e)
                transient = (
                    "503" in msg
                    or "UNAVAILABLE" in msg
                    or "429" in msg
                    or "RESOURCE_EXHAUSTED" in msg
                )
                if started or not transient:
                    raise
        time.sleep(2.5 + random.random())
    raise last_err or RuntimeError("503 UNAVAILABLE: all models are busy")


def owner_unlock_form(prefix):
    st.markdown(T("owner_enter"))
    pw = st.text_input(
        T("owner_pw"),
        type="password",
        label_visibility="collapsed",
        placeholder=T("owner_pw"),
        key=f"{prefix}_owner_pw",
    )
    remember = st.checkbox(T("owner_remember"), key=f"{prefix}_owner_rem")
    if st.button(T("owner_go"), type="primary", key=f"{prefix}_owner_btn"):
        status, n = try_owner_password(pw)
        if status == "ok":
            st.session_state["owner_unlocked"] = True
            st.session_state.pop("owner_logged_out", None)
            if remember:
                st.session_state["set_owner_cookie"] = True
            st.rerun()
        elif status == "locked":
            st.error(T("owner_locked", n=n))
        else:
            st.error(T("owner_bad", n=n))


uid = get_user_id()
remember_uid(uid)

if st.session_state.pop("set_owner_cookie", False) and owner_session_valid():
    components.html(
        f"""
        <script>
        window.parent.document.cookie =
            "{OWNER_COOKIE}={owner_token()}; {cookie_flags(2592000)}";
        </script>
        """,
        height=0,
    )
if st.session_state.pop("set_pro_cookie", False) and owner_session_valid():
    components.html(
        f"""
        <script>
        window.parent.document.cookie =
            "{PRO_COOKIE}={pro_cookie_value()}; {cookie_flags(2592000)}";
        </script>
        """,
        height=0,
    )
if st.session_state.pop("set_lang_cookie", False):
    components.html(
        f"""
        <script>
        window.parent.document.cookie =
            "{LANG_COOKIE}={LANG}; {cookie_flags(31536000)}";
        </script>
        """,
        height=0,
    )
if st.session_state.pop("clear_owner_cookie", False):
    components.html(
        f"""
        <script>
        const d = window.parent.document;
        d.cookie = "{OWNER_COOKIE}=; {cookie_flags(0)}";
        d.cookie = "{PRO_COOKIE}=; {cookie_flags(0)}";
        </script>
        """,
        height=0,
    )

if st.session_state.get("current_uid") != uid:
    st.session_state.current_uid = uid
    st.session_state.chats_data = load_chats(uid)
    st.session_state.streaming = False
    st.session_state.partial = ""
    st.session_state.streaming_chat_id = None

st.session_state.setdefault("chats_data", load_chats(uid))
st.session_state.setdefault("streaming", False)
st.session_state.setdefault("partial", "")
st.session_state.setdefault("streaming_chat_id", None)

chats_data = st.session_state.chats_data

if st.session_state.streaming:
    partial = clean_math_artifacts(st.session_state.partial).strip()
    stopped_note = T("stopped")
    content = f"{partial}\n\n_{stopped_note}_" if partial else f"_{stopped_note}_"
    target_id = st.session_state.streaming_chat_id or chats_data["active_chat_id"]
    target_chat = next(
        (c for c in chats_data["chats"] if c["id"] == target_id),
        get_active_chat(chats_data),
    )
    target_chat["messages"].append(
        {"role": "assistant", "content": content, "sources": []}
    )
    save_chats(uid, chats_data)
    st.session_state.streaming = False
    st.session_state.partial = ""
    st.session_state.streaming_chat_id = None

active_chat = get_active_chat(chats_data)
user_major = chats_data.get("major", TRACK_OTHER)
user_display_name = (chats_data.get("display_name") or "").strip()
track_modules = list_track_modules(TRACK_CS_SE_Y3)
labels_map = track_labels()


def pick(q):
    st.session_state.pending = q


def queue_retry(q):
    st.session_state.retry_q = q


def show_retry_button(q, key):
    st.button(T("retry"), key=key, on_click=queue_retry, args=(q,))


def build_search_query(question, messages):
    prev = [
        m["content"]
        for m in messages[:-1]
        if m["role"] == "user" and not m["content"].startswith("📎")
    ]
    if prev and len(question.split()) <= 5:
        return f"{prev[-1]} {question}"
    return question


def build_history(messages, max_msgs=4, max_chars=450):
    lines = []
    for m in messages[:-1][-max_msgs:]:
        text = m["content"]
        if text.startswith("📎") or "تمت فهرسة" in text or ": indexed " in text:
            continue
        who = "المستخدم" if m["role"] == "user" else "المساعد"
        lines.append(f"{who}: {text[:max_chars]}")
    return "\n".join(lines)


def _md_escape(text):
    for ch in ("\\", "_", "*", "`", "[", "]"):
        text = text.replace(ch, "\\" + ch)
    return text


def show_sources(sources, active_module=None):
    if active_module:
        st.markdown(
            f'<span class="mod-badge">{T("module_badge")}{html.escape(str(active_module))}</span>',
            unsafe_allow_html=True,
        )
    if not sources:
        return

    grouped = {}
    for src, page in _normalize_cached_sources(sources):
        pages = grouped.setdefault(str(src), [])
        if str(page) not in pages:
            pages.append(str(page))
    for pages in grouped.values():
        pages.sort(key=lambda p: (0, int(p)) if p.isdigit() else (1, 0))

    first_file = next(iter(grouped))
    first_pages = grouped[first_file]
    short = first_file if len(first_file) <= 38 else first_file[:35] + "…"
    sep = T("list_sep")
    label = f"📎 {_md_escape(short)} · {T('page_abbr')} {_md_escape(sep.join(first_pages[:3]))}"
    more = sum(len(v) for v in grouped.values()) - min(len(first_pages), 3)
    if more > 0:
        label += T("more_sources", n=more)

    with st.expander(label, expanded=False):
        chips = "".join(
            f'<span class="chip">📄 {html.escape(name)} · {T("page_abbr")} {html.escape(sep.join(pages))}</span>'
            for name, pages in grouped.items()
        )
        st.markdown(chips, unsafe_allow_html=True)


def get_uploaded_file_size_mb(uploaded_file):
    size_bytes = getattr(uploaded_file, "size", None)
    if size_bytes is None:
        buf = uploaded_file.getvalue()
        size_bytes = len(buf)
    return size_bytes / (1024 * 1024)


def index_files(files, chat_id, user_id):
    existing_sources = set(list_sources(chat_id, user_id).keys())
    max_bytes = MAX_FILE_SIZE_MB * 1024 * 1024
    lines = []
    indexed_any = False

    for up in files:
        size_mb = get_uploaded_file_size_mb(up)
        if size_mb * 1024 * 1024 > max_bytes:
            lines.append(
                T("file_too_big", name=_md_escape(up.name), size=size_mb, max=MAX_FILE_SIZE_MB)
            )
            continue

        is_new_source = up.name not in existing_sources
        if is_new_source and len(existing_sources) >= MAX_FILES_PER_CHAT:
            lines.append(
                T("file_limit", name=_md_escape(up.name), max=MAX_FILES_PER_CHAT)
            )
            continue

        pages = count_document_pages(up, up.name)
        if pages is not None and pages > MAX_PDF_PAGES:
            lines.append(
                T("file_too_many_pages", name=_md_escape(up.name), pages=pages, max=MAX_PDF_PAGES)
            )
            continue

        notes = []
        try:
            n = chunk_document(up, up.name, chat_id, user_id, report=notes)
        except Exception:
            log.exception("file indexing failed")
            lines.append(T("file_failed", name=_md_escape(up.name)))
            continue
        if n:
            existing_sources.add(up.name)
            indexed_any = True
            lines.append(T("file_indexed", name=_md_escape(up.name), n=n))
        else:
            lines.append(T("file_empty", name=_md_escape(up.name)))
        for note in notes:
            lines.append(f"ℹ️ {note}")

    if indexed_any:
        build_index(chat_id, user_id)
        invalidate_cache(chat_id, user_id)

    return "\n\n".join(lines)


with st.sidebar:
    st.markdown(
        "<div class='side-logo'>DarsAI</div>",
        unsafe_allow_html=True,
    )

    profile_label = (
        f"👤 {_md_escape(user_display_name)}" if user_display_name else f"👤 {T('user_default')}"
    )
    # المعرّف سرّي (من يعرفه يدخل حساب صاحبه)، فلا يُعرض إلا للمالك
    st.caption(f"{profile_label} · `{uid}`" if uid == OWNER_UID else profile_label)
    st.caption(T("track_line", label=labels_map.get(user_major, labels_map[TRACK_OTHER])))
    if uid == OWNER_UID and (OWNER_PASSWORD or PRO_TOKEN) and not is_local_request():
        if st.button(T("owner_logout"), key="owner_logout", use_container_width=True):
            st.session_state.pop("owner_unlocked", None)
            st.session_state["owner_logged_out"] = True
            st.session_state["clear_owner_cookie"] = True
            st.rerun()

    with st.expander(T("edit_profile"), expanded=False):
        major_options = [TRACK_CS_SE_Y3, TRACK_OTHER]
        edit_major = st.radio(
            T("major"),
            options=major_options,
            index=major_options.index(user_major),
            format_func=lambda k: labels_map[k],
            key=f"edit_major_{uid}",
        )
        edit_name = st.text_input(
            T("name_optional"),
            value=user_display_name,
            placeholder=T("name_example"),
            max_chars=MAX_DISPLAY_NAME_CHARS,
            key=f"edit_name_{uid}",
        )
        if uid != OWNER_UID and is_owner_login_name(edit_name):
            owner_unlock_form("side")
        elif st.button(T("save"), key=f"save_profile_{uid}", use_container_width=True):
            chats_data["major"] = edit_major
            chats_data["display_name"] = edit_name.strip()
            chats_data["onboarding_done"] = True
            uid = persist_user_session(uid, chats_data)
            st.session_state.current_uid = uid
            st.rerun()

    if st.button(T("new_chat_btn"), use_container_width=True):
        if len(chats_data["chats"]) >= MAX_CHATS_PER_USER and uid != OWNER_UID:
            st.warning(T("too_many_chats", max=MAX_CHATS_PER_USER))
        else:
            new_c = new_chat()
            chats_data["chats"].append(new_c)
            chats_data["active_chat_id"] = new_c["id"]
            uid = persist_user_session(uid, chats_data)
            st.session_state.current_uid = uid
            st.rerun()

    st.caption(T("chats"))
    for chat in reversed(chats_data["chats"]):
        is_active = chat["id"] == active_chat["id"]
        col1, col2 = st.columns([5, 1])
        btn_label = f"{'💬 ' if is_active else '🗨️ '}{_md_escape(display_title(chat['title']))}"
        if col1.button(
            btn_label,
            key=f"chat_sel_{uid}_{chat['id']}",
            use_container_width=True,
            type="primary" if is_active else "secondary",
        ):
            chats_data["active_chat_id"] = chat["id"]
            st.rerun()

        if col2.button("🗑", key=f"chat_del_{uid}_{chat['id']}", help=T("delete_chat")):
            delete_chat_data(chat["id"], uid)
            chats_data["chats"] = [c for c in chats_data["chats"] if c["id"] != chat["id"]]
            if not chats_data["chats"]:
                fresh = new_chat()
                chats_data["chats"].append(fresh)
                chats_data["active_chat_id"] = fresh["id"]
            elif chats_data["active_chat_id"] == chat["id"]:
                chats_data["active_chat_id"] = chats_data["chats"][-1]["id"]
            uid = persist_user_session(uid, chats_data)
            st.session_state.current_uid = uid
            st.rerun()

    st.divider()

    if user_major == TRACK_CS_SE_Y3:
        grouped_track = get_grouped_track_files(TRACK_CS_SE_Y3)
        total_track_pdfs = sum(len(v) for v in grouped_track.values())
        st.caption(T("track_lessons", n=total_track_pdfs))
        if grouped_track:
            for mod_name, files_list in grouped_track.items():
                st.markdown(f"**📂 {html.escape(mod_name)}** ({len(files_list)})")
                chips_html = "".join(
                    f'<span class="track-chip">📄 {html.escape(fname)}</span>'
                    for fname, _fpath in files_list
                )
                st.markdown(chips_html, unsafe_allow_html=True)
        else:
            st.caption(T("no_track_lessons"))

    sources_in_db = list_sources(active_chat["id"], uid)
    if sources_in_db:
        st.caption(T("my_files", n=len(sources_in_db), max=MAX_FILES_PER_CHAT))
        for name, n in sources_in_db.items():
            with st.container(border=True):
                col1, col2 = st.columns([5, 1])
                col1.markdown(f"**{_md_escape(name)}**")
                col1.caption(T("chunks_n", n=n))
                if col2.button(
                    "🗑", key=f"del_{uid}_{active_chat['id']}_{name}", help=T("delete_file")
                ):
                    delete_chunks(name, active_chat["id"], uid)
                    build_index(active_chat["id"], uid)
                    invalidate_cache(active_chat["id"], uid)
                    st.rerun()
    else:
        st.caption(T("no_files", max=MAX_FILES_PER_CHAT, mb=MAX_FILE_SIZE_MB))

    if uid == OWNER_UID:
        st.divider()
        with st.expander(T("admin_title"), expanded=False):
            existing_mods = list_track_modules(TRACK_CS_SE_Y3)
            new_mod_opt = T("admin_new_mod_opt")
            mod_choices = existing_mods + [new_mod_opt]
            selected_mod_choice = st.selectbox(
                T("admin_pick_mod"),
                options=mod_choices,
                key=f"admin_mod_select_{uid}",
            )
            if selected_mod_choice == new_mod_opt:
                custom_mod = st.text_input(
                    T("admin_new_mod_label"),
                    key=f"admin_new_mod_{uid}",
                )
                target_mod = sanitize_module_name(custom_mod)
            else:
                target_mod = selected_mod_choice

            admin_pdfs = st.file_uploader(
                T("admin_upload", mod=target_mod),
                type=["pdf", "pptx"],
                accept_multiple_files=True,
                key=f"admin_track_pdfs_{uid}",
            )
            if st.button(T("admin_index_btn"), key=f"idx_track_btn_{uid}", use_container_width=True):
                with st.spinner(T("admin_indexing")):
                    total_files, indexed_files = sync_and_rebuild_track_index(
                        TRACK_CS_SE_Y3,
                        uploaded_files=admin_pdfs,
                        target_module=target_mod,
                    )
                st.success(T("admin_indexed", done=indexed_files, total=total_files))
                st.rerun()

            grouped_for_admin = get_grouped_track_files(TRACK_CS_SE_Y3)
            for mod_name, files_list in grouped_for_admin.items():
                st.caption(f"📂 {mod_name}")
                for fname, _fpath in files_list:
                    c1, c2 = st.columns([5, 1])
                    c1.caption(f"📄 {fname}")
                    if c2.button(
                        "🗑",
                        key=f"del_track_{mod_name}_{fname}",
                        help=T("admin_delete_track"),
                    ):
                        delete_shared_track_source(fname, module_name=mod_name, track_id=TRACK_CS_SE_Y3)
                        st.rerun()

    if active_chat["messages"]:
        st.divider()
        if st.button(T("clear_chat"), use_container_width=True):
            active_chat["messages"] = []
            active_chat["title"] = "محادثة جديدة"
            uid = persist_user_session(uid, chats_data)
            st.session_state.current_uid = uid
            st.rerun()


def finish_onboarding(major, name):
    chats_data["major"] = major
    chats_data["display_name"] = (name or "").strip()
    chats_data["onboarding_done"] = True
    new_uid = persist_user_session(uid, chats_data)
    st.session_state.current_uid = new_uid
    st.rerun()


def build_welcome_html(name, track_ready, own_files_count):
    hello = T("hello_name", name=html.escape(name)) if name else T("hello")
    chips = ""
    if track_ready and not own_files_count:
        title = T("w_track_title")
        sub = html.escape(labels_map[TRACK_CS_SE_Y3])
        chips = "".join(
            f'<span class="track-chip">📂 {html.escape(m)}</span>' for m in track_modules
        )
        chips = f'<div class="w-chips">{chips}</div>'
        steps = [
            (T("w_t1"), T("w_t1d")),
            (T("w_ask"), T("w_t2d")),
            (T("w_verify"), T("w_t3d")),
        ]
        tags = [T("w_tag_attach")]
    elif own_files_count:
        title = T("w_files_title")
        sub = T("w_files_sub", n=own_files_count)
        steps = [
            (T("w_ask"), T("w_f1d")),
            (T("w_read"), T("w_f2d")),
            (T("w_verify"), T("w_f3d")),
        ]
        tags = []
    else:
        title = T("w_start_title")
        sub = T("w_start_sub")
        steps = [
            (T("w_s1"), T("w_s1d")),
            (T("w_s2"), T("w_s2d")),
            (T("w_ask"), T("w_s3d")),
        ]
        tags = [
            T("w_tag_types"),
            T("w_tag_max", n=MAX_FILES_PER_CHAT),
            T("w_tag_size", mb=MAX_FILE_SIZE_MB),
            T("w_tag_img"),
        ]

    steps_html = "".join(
        f'<div class="w-step"><div class="w-num">{i}</div>'
        f"<div><b>{html.escape(st_title)}</b><span>{html.escape(st_desc)}</span></div></div>"
        for i, (st_title, st_desc) in enumerate(steps, 1)
    )
    tags_html = "".join(f'<span class="w-tag">{html.escape(tag)}</span>' for tag in tags)
    if tags_html:
        tags_html = f'<div class="w-tags">{tags_html}</div>'
    return (
        '<div class="welcome-card">'
        f'<div class="w-hello">{hello}</div>'
        f'<div class="w-title">{html.escape(title)}</div>'
        f'<div class="w-sub">{sub}</div>'
        f"{chips}"
        f'<div class="w-steps">{steps_html}</div>'
        f"{tags_html}"
        "</div>"
    )


if not chats_data.get("onboarding_done"):
    st.markdown(
        f"""
        <div class="onb-head">
            <h2>{html.escape(T("onb_title"))}</h2>
            <p>{html.escape(T("onb_sub"))}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    onb_name = st.text_input(
        T("onb_name_label"),
        value=user_display_name,
        placeholder=T("onb_name_ph"),
        label_visibility="collapsed",
        max_chars=MAX_DISPLAY_NAME_CHARS,
        key="onboarding_name_input",
    )
    if is_owner_login_name(onb_name):
        owner_unlock_form("onb")
        st.stop()
    col_cs, col_other = st.columns(2)
    with col_cs:
        st.markdown(
            f"""
            <div class="onb-card featured">
                <div class="onb-ico">💻</div>
                <div class="onb-title">{html.escape(T("onb_cs_title"))}</div>
                <div class="onb-sub">{html.escape(T("onb_cs_sub"))}</div>
                <div class="onb-li">{html.escape(T("onb_cs_l1"))}</div>
                <div class="onb-li">{html.escape(T("onb_cs_l2"))}</div>
                <div class="onb-li">{html.escape(T("onb_cs_l3"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            T("onb_start"),
            type="primary",
            use_container_width=True,
            key="onb_pick_cs",
        ):
            finish_onboarding(TRACK_CS_SE_Y3, onb_name)
    with col_other:
        st.markdown(
            f"""
            <div class="onb-card">
                <div class="onb-ico">🎓</div>
                <div class="onb-title">{html.escape(T("onb_other_title"))}</div>
                <div class="onb-sub">{html.escape(T("onb_other_sub"))}</div>
                <div class="onb-li">{html.escape(T("onb_other_l1"))}</div>
                <div class="onb-li">{html.escape(T("onb_other_l2"))}</div>
                <div class="onb-li">{html.escape(T("onb_other_l3"))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            T("onb_start"),
            use_container_width=True,
            key="onb_pick_other",
        ):
            finish_onboarding(TRACK_OTHER, onb_name)
    st.stop()

if user_major == TRACK_CS_SE_Y3 and track_modules:
    stored_mode = active_chat.get("module_mode", MODE_AUTO)
    scope_options = [MODE_ALL] + track_modules

    def _fmt_scope(opt):
        return T("scope_all") if opt == MODE_ALL else f"📂 {opt}"

    st.markdown(
        f'<div class="scope-head"><span class="scope-title">{html.escape(T("scope_title"))}</span>'
        f'<span class="scope-hint">{html.escape(T("scope_hint"))}</span></div>',
        unsafe_allow_html=True,
    )
    try:
        scope_box = st.container(key="scope_bar")
    except TypeError:
        scope_box = st.container()
    with scope_box:
        if hasattr(st, "pills"):
            picked = st.pills(
                T("scope_label"),
                options=scope_options,
                selection_mode="single",
                default=stored_mode if stored_mode in scope_options else None,
                format_func=_fmt_scope,
                label_visibility="collapsed",
                key=f"scope_pills_{uid}_{active_chat['id']}",
            )
            picked_mode = picked if picked else MODE_AUTO
        else:
            fallback_options = [MODE_AUTO] + scope_options
            picked_mode = st.selectbox(
                T("scope_label"),
                options=fallback_options,
                index=fallback_options.index(stored_mode) if stored_mode in fallback_options else 0,
                format_func=lambda o: T("scope_auto") if o == MODE_AUTO else _fmt_scope(o),
                label_visibility="collapsed",
                key=f"mod_mode_{uid}_{active_chat['id']}",
            )
    if picked_mode != active_chat.get("module_mode", MODE_AUTO):
        active_chat["module_mode"] = picked_mode
        uid = persist_user_session(uid, chats_data)
        st.session_state.current_uid = uid
else:
    active_chat.setdefault("module_mode", MODE_AUTO)

pending = st.session_state.pop("pending", None)

retry_q = st.session_state.pop("retry_q", None)
if retry_q:
    _msgs = active_chat["messages"]
    if _msgs and _msgs[-1]["role"] == "user" and _msgs[-1]["content"] == retry_q:
        _msgs.pop()
    pending = retry_q

welcome = st.empty()
if not active_chat["messages"] and pending is None:
    with welcome.container():
        own_chunks = sum(list_sources(active_chat["id"], uid).values())
        track_ready = user_major == TRACK_CS_SE_Y3 and bool(
            list_shared_track_sources(TRACK_CS_SE_Y3)
        )
        st.markdown(
            build_welcome_html(user_display_name, track_ready, own_chunks),
            unsafe_allow_html=True,
        )
        if has_any_searchable_docs(active_chat["id"], uid, user_major):
            st.markdown(T("examples_title"))
            for ex in examples_list():
                st.button(
                    ex,
                    key=f"ex_{ex}",
                    on_click=pick,
                    args=(ex,),
                    use_container_width=True,
                )

for m in active_chat["messages"]:
    avatar = "🧑‍🎓" if m["role"] == "user" else "📚"
    with st.chat_message(m["role"], avatar=avatar):
        st.markdown(m["content"])
        if m.get("sources"):
            show_sources(m["sources"], active_module=m.get("module"))

st.markdown(
    f'<div class="verify-note-input">{html.escape(T("verify_note"))}</div>',
    unsafe_allow_html=True,
)

prompt = st.chat_input(
    T("chat_placeholder"),
    accept_file="multiple",
    file_type=["pdf", "pptx"],
)

_last = active_chat["messages"][-1] if active_chat["messages"] else None
if (
    not prompt
    and pending is None
    and _last
    and _last["role"] == "user"
    and not _last["content"].startswith("📎")
):
    show_retry_button(_last["content"], "retry_btn_idle")

question = None
if prompt:
    if prompt.files:
        names = T("list_sep").join(f.name for f in prompt.files)
        active_chat["messages"].append({"role": "user", "content": f"📎 {names}", "sources": []})
        uid = persist_user_session(uid, chats_data)
        st.session_state.current_uid = uid
        with st.spinner(T("indexing_files")):
            result = index_files(prompt.files, active_chat["id"], uid)
        active_chat["messages"].append({"role": "assistant", "content": result, "sources": []})
        uid = persist_user_session(uid, chats_data)
        st.session_state.current_uid = uid
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(f"📎 {names}")
        with st.chat_message("assistant", avatar="📚"):
            st.markdown(result)
    question = prompt.text.strip() if prompt.text else None
elif pending:
    question = pending.strip() if isinstance(pending, str) else pending

if question and len(question) > MAX_QUESTION_CHARS:
    st.warning(T("question_too_long", max=MAX_QUESTION_CHARS))
    question = None

if question:
    is_first_question = not any(
        m["role"] == "user" and not m["content"].startswith("📎")
        for m in active_chat["messages"]
    )
    title_updated = False
    if is_first_question and active_chat["title"] in DEFAULT_TITLES:
        short_title = question.strip().replace("\n", " ")
        new_short_title = short_title[:32] + ("..." if len(short_title) > 32 else "")
        if new_short_title and new_short_title != active_chat["title"]:
            active_chat["title"] = new_short_title
            title_updated = True

    active_chat["messages"].append({"role": "user", "content": question, "sources": []})
    uid = persist_user_session(uid, chats_data)
    st.session_state.current_uid = uid
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="📚"):
        scroll_to_answer()
        history = build_history(active_chat["messages"])
        cached_hit = lookup_cache(chat_id=active_chat["id"], query=question, user_id=uid) if not history.strip() else None

        if cached_hit is not None:
            answer = clean_math_artifacts(cached_hit.get("answer", ""))
            sources = _normalize_cached_sources(cached_hit.get("sources", []))
            st.markdown(answer)
            if sources:
                show_sources(sources)

            active_chat["messages"].append(
                {
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                }
            )

            if (
                ENABLE_AI_TITLE
                and is_first_question
                and answer.strip()
                and not is_no_answer(answer)
            ):
                ai_title = generate_title(question, answer)
                if ai_title and ai_title != active_chat["title"]:
                    active_chat["title"] = ai_title
                    title_updated = True

            uid = persist_user_session(uid, chats_data)
            st.session_state.current_uid = uid
            if title_updated:
                st.rerun()

        elif not os.environ.get("GEMINI_API_KEY"):
            log.error("GEMINI_API_KEY is not set")
            st.error(T("no_api_key"))
            show_retry_button(question, "retry_btn_nokey")
        elif (quota_block := consume_question(uid, client_ip())) is not None:
            st.warning(T(f"quota_{quota_block}"))
        else:
            st.session_state.streaming = True
            st.session_state.partial = ""
            st.session_state.streaming_chat_id = active_chat["id"]
            stop_event = threading.Event()

            queue_notice = st.empty()
            status = st.empty()
            status.markdown(typing_html(), unsafe_allow_html=True)

            stop_slot = st.empty()
            if stop_slot.button(T("stop_btn"), key="stop_btn"):
                stop_event.set()

            sem = get_api_semaphore()
            if not sem.acquire(blocking=False):
                queue_notice.info(T("queue_wait"))
                sem.acquire()

            resolved_module = None
            raw_answer = ""
            try:
                queue_notice.empty()
                is_summary = any(k in question for k in SUMMARY_KEYWORDS)
                k_val = 4 if is_summary else 6
                docs, resolved_module = retrieve_for_user(
                    build_search_query(question, active_chat["messages"]),
                    active_chat["id"],
                    uid,
                    user_major,
                    selected_mode=active_chat.get("module_mode", MODE_AUTO),
                    k=k_val,
                )

                if not docs:
                    queue_notice.empty()
                    status.empty()
                    stop_slot.empty()
                    st.session_state.streaming = False
                    st.session_state.streaming_chat_id = None
                    st.warning(T("no_docs"))
                    show_retry_button(question, "retry_btn_nodocs")
                else:
                    status_cleared = [False]

                    def gen():
                        for piece in stream_with_retry(
                            question,
                            docs,
                            history,
                            stop_flag=stop_event,
                            chat_id=active_chat["id"],
                            user_id=uid,
                            use_cache=True,
                        ):
                            if stop_event.is_set():
                                break
                            if piece and not status_cleared[0]:
                                status.empty()
                                status_cleared[0] = True
                            if piece:
                                st.session_state.partial += piece
                                yield piece

                    try:
                        raw_answer = st.write_stream(gen())
                    except Exception as e:
                        queue_notice.empty()
                        status.empty()
                        stop_slot.empty()
                        st.session_state.streaming = False
                        st.session_state.streaming_chat_id = None
                        err_msg = str(e)
                        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
                            st.error(T("rate_limit"))
                        else:
                            st.error(T("gemini_fail"))
                        log.exception("answer generation failed")
                        show_retry_button(question, "retry_btn_fail")
                        raw_answer = None
            finally:
                sem.release()

            queue_notice.empty()
            stop_slot.empty()
            st.session_state.streaming = False
            st.session_state.partial = ""
            st.session_state.streaming_chat_id = None

            if raw_answer is not None:
                answer = clean_math_artifacts(raw_answer)
                if stop_event.is_set() and answer.strip():
                    answer = f"{answer.strip()}\n\n_{T('stopped')}_"
                sources = [] if is_no_answer(answer) else unique_sources(docs)
                if sources:
                    show_sources(sources, active_module=resolved_module)

                active_chat["messages"].append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "sources": sources,
                        "module": resolved_module,
                    }
                )

                if (
                    ENABLE_AI_TITLE
                    and is_first_question
                    and answer.strip()
                    and not is_no_answer(answer)
                    and not stop_event.is_set()
                ):
                    ai_title = generate_title(question, answer)
                    if ai_title and ai_title != active_chat["title"]:
                        active_chat["title"] = ai_title
                        title_updated = True

                uid = persist_user_session(uid, chats_data)
                st.session_state.current_uid = uid
                if title_updated:
                    st.rerun()