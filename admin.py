"""
DarsAI Admin — لوحة قراءة بيانات المستخدمين والدروس (للقراءة فقط).

التشغيل من مجلد المشروع الرئيسي (حيث مجلد data و .streamlit):
    python -m streamlit run admin/admin_app.py --server.port 8502

ملاحظات:
- لا تنشر هذه اللوحة على الإنترنت: فيها محادثات المستخدمين. شغّلها على جهازك فقط.
- إن أردت حمايتها بكلمة مرور:  $env:DARSAI_ADMIN_PASSWORD = "كلمة_سر"
- لتحديد مجلد البيانات يدوياً:  $env:DARSAI_DATA = "C:\\...\\DarsAI\\data"
"""

import hmac
import html
import json
import os
from datetime import datetime

import pandas as pd
import streamlit as st

NO_ANSWER = "لا أعرف بناءً على محتوى الملف"
TRACK_PREFIX = "track_"
MAJOR_LABELS = {"cs_se_y3": "إعلام آلي – هندسة برمجيات"}
SUPPORTED_EXT = (".pdf", ".pptx")

st.set_page_config(page_title="DarsAI Admin", page_icon="🛠️", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 2rem; max-width: 1250px; }
    .msg-body { white-space: pre-wrap; line-height: 1.8; }
    .src-line { color: #8F8C84; font-size: 0.8rem; margin-top: 0.4rem; }
    .mod-tag {
        display: inline-block; padding: 1px 9px; border-radius: 999px; font-size: 0.75rem;
        background: rgba(56,189,248,0.14); color: #7DD3FC; margin-inline-start: 6px;
    }
    .bad-tag {
        display: inline-block; padding: 1px 9px; border-radius: 999px; font-size: 0.75rem;
        background: rgba(217,119,87,0.18); color: #F3A58A; margin-inline-start: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ───────────────────────── حماية اختيارية ─────────────────────────
_pw = os.environ.get("DARSAI_ADMIN_PASSWORD")
if _pw and not st.session_state.get("admin_ok"):
    st.title("🔒 DarsAI Admin")
    entered = st.text_input("كلمة المرور", type="password")
    if entered:
        if hmac.compare_digest(entered, _pw):
            st.session_state["admin_ok"] = True
            st.rerun()
        else:
            st.error("كلمة المرور غير صحيحة.")
    st.stop()


# ───────────────────────── قراءة البيانات ─────────────────────────
def find_data_root():
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = []
    if os.environ.get("DARSAI_DATA"):
        candidates.append(os.environ["DARSAI_DATA"])
    for base in (os.getcwd(), here, os.path.dirname(here)):
        candidates.append(os.path.join(base, "data"))
    for c in candidates:
        if os.path.isdir(os.path.join(c, "users")):
            return c
    return candidates[0]


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def fmt_time(ts):
    if not ts:
        return "—"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def chunk_text(c):
    return c.get("text") or c.get("page_content") or (c.get("metadata") or {}).get("text") or ""


def chunk_source(c):
    return c.get("source") or (c.get("metadata") or {}).get("source") or "؟"


def chunk_page(c):
    for k in ("page_number", "page"):
        if c.get(k) is not None:
            return c[k]
    meta = c.get("metadata") or {}
    return meta.get("page_number", meta.get("page", "؟"))


def summarize_chunks(chunks):
    """ملخص لكل ملف: عدد المقاطع والصفحات والأحرف."""
    per = {}
    for c in chunks:
        s = chunk_source(c)
        d = per.setdefault(s, {"chunks": 0, "pages": set(), "chars": 0})
        d["chunks"] += 1
        d["pages"].add(chunk_page(c))
        d["chars"] += len(chunk_text(c))
    return [
        {"file": s, "chunks": d["chunks"], "pages": len(d["pages"]), "chars": d["chars"]}
        for s, d in sorted(per.items())
    ]


def is_upload_msg(m):
    return m.get("role") == "user" and str(m.get("content", "")).startswith("📎")


@st.cache_data(ttl=15, show_spinner=False)
def load_users(root):
    users_dir = os.path.join(root, "users")
    users = []
    if not os.path.isdir(users_dir):
        return users
    for uid in sorted(os.listdir(users_dir)):
        udir = os.path.join(users_dir, uid)
        if not os.path.isdir(udir) or uid.startswith(TRACK_PREFIX):
            continue
        cpath = os.path.join(udir, "chats.json")
        data = read_json(cpath, {})
        chats = []
        for chat in data.get("chats") or []:
            cid = chat.get("id", "")
            chunks = read_json(os.path.join(udir, "chats", cid, "chunks.json"), [])
            chats.append(
                {
                    "id": cid,
                    "title": chat.get("title", ""),
                    "mode": chat.get("module_mode", "auto"),
                    "messages": chat.get("messages") or [],
                    "files": summarize_chunks(chunks) if isinstance(chunks, list) else [],
                }
            )
        mtime = os.path.getmtime(cpath) if os.path.exists(cpath) else 0
        users.append(
            {
                "uid": uid,
                "name": (data.get("display_name") or "").strip(),
                "major": data.get("major", ""),
                "chats": chats,
                "mtime": mtime,
            }
        )
    return users


def user_label(u):
    if u["uid"] == "owner":
        return "المالك (أنت)"
    return u["name"] or "بدون اسم"


def count_questions(u):
    return sum(
        1
        for c in u["chats"]
        for m in c["messages"]
        if m.get("role") == "user" and not is_upload_msg(m)
    )


def user_files_count(u):
    return sum(len(c["files"]) for c in u["chats"])


def users_dataframe(users):
    rows = []
    for u in users:
        rows.append(
            {
                "المستخدم": user_label(u),
                "المعرّف": u["uid"],
                "التخصص": MAJOR_LABELS.get(u["major"], u["major"] or "—"),
                "المحادثات": len(u["chats"]),
                "الأسئلة": count_questions(u),
                "ملفاته": user_files_count(u),
                "آخر نشاط": fmt_time(u["mtime"]),
                "_ts": u["mtime"],
            }
        )
    return pd.DataFrame(rows)


def questions_dataframe(users):
    rows = []
    for u in users:
        for c in u["chats"]:
            msgs = c["messages"]
            for i, m in enumerate(msgs):
                if m.get("role") != "user" or is_upload_msg(m):
                    continue
                nxt = msgs[i + 1] if i + 1 < len(msgs) and msgs[i + 1].get("role") == "assistant" else None
                if nxt is None:
                    status = "بلا إجابة (فشل)"
                elif NO_ANSWER in str(nxt.get("content", "")):
                    status = "لا أعرف"
                else:
                    status = "أُجيب"
                rows.append(
                    {
                        "المستخدم": user_label(u),
                        "المحادثة": c["title"],
                        "السؤال": str(m.get("content", "")),
                        "الحالة": status,
                        "المادة": (nxt or {}).get("module") or "—",
                        "المصادر": len((nxt or {}).get("sources") or []),
                    }
                )
    return pd.DataFrame(rows)


@st.cache_data(ttl=15, show_spinner=False)
def load_tracks(root):
    """دروس التخصص: ما على القرص مقابل ما هو مفهرس فعلاً."""
    users_dir = os.path.join(root, "users")
    out = []
    if not os.path.isdir(users_dir):
        return out
    for uid in sorted(os.listdir(users_dir)):
        if not uid.startswith(TRACK_PREFIX):
            continue
        track_id = uid[len(TRACK_PREFIX):]
        chunks = read_json(
            os.path.join(users_dir, uid, "chats", uid, "chunks.json"), []
        )
        indexed = {r["file"]: r for r in summarize_chunks(chunks if isinstance(chunks, list) else [])}

        pdfs_dir = os.path.join(root, "tracks", track_id, "pdfs")
        on_disk = []  # (module, file)
        if os.path.isdir(pdfs_dir):
            for entry in sorted(os.listdir(pdfs_dir)):
                p = os.path.join(pdfs_dir, entry)
                if os.path.isfile(p) and entry.lower().endswith(SUPPORTED_EXT):
                    on_disk.append(("(بدون مادة)", entry))
                elif os.path.isdir(p):
                    mods = [f for f in sorted(os.listdir(p)) if f.lower().endswith(SUPPORTED_EXT)]
                    if not mods:
                        on_disk.append((entry, None))
                    for f in mods:
                        on_disk.append((entry, f))

        rows = []
        seen_files = set()
        for module, fname in on_disk:
            if fname is None:
                rows.append({"المادة": module, "الملف": "— (مجلد فارغ)", "المقاطع": 0,
                             "الصفحات": 0, "الحالة": "⚠️ لا ملفات"})
                continue
            seen_files.add(fname)
            r = indexed.get(fname)
            rows.append(
                {
                    "المادة": module,
                    "الملف": fname,
                    "المقاطع": r["chunks"] if r else 0,
                    "الصفحات": r["pages"] if r else 0,
                    "الحالة": "✅ مفهرس" if r else "⚠️ غير مفهرس",
                }
            )
        for fname, r in indexed.items():
            if fname not in seen_files:
                rows.append({"المادة": "؟", "الملف": fname, "المقاطع": r["chunks"],
                             "الصفحات": r["pages"], "الحالة": "⚠️ مفهرس لكن غير موجود على القرص"})
        dup = pd.Series([f for _m, f in on_disk if f]).duplicated(keep=False)
        dup_names = sorted({f for (_m, f), d in zip([x for x in on_disk if x[1]], dup) if d})
        out.append({"track_id": track_id, "uid": uid, "rows": rows, "dups": dup_names})
    return out


def show_df(df, **kw):
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def render_message(m):
    role = m.get("role", "assistant")
    avatar = "🧑‍🎓" if role == "user" else "📚"
    with st.chat_message(role, avatar=avatar):
        body = html.escape(str(m.get("content", "")))
        st.markdown(f'<div class="msg-body" dir="auto">{body}</div>', unsafe_allow_html=True)
        extra = ""
        if m.get("module"):
            extra += f'<span class="mod-tag">🎯 {html.escape(str(m["module"]))}</span>'
        if NO_ANSWER in str(m.get("content", "")):
            extra += '<span class="bad-tag">لا أعرف</span>'
        srcs = m.get("sources") or []
        if srcs:
            parts = []
            for s in srcs:
                if isinstance(s, (list, tuple)) and len(s) >= 2:
                    parts.append(f"{s[0]} · ص{s[1]}")
                else:
                    parts.append(str(s))
            extra += f'<div class="src-line">📎 {html.escape(" | ".join(parts))}</div>'
        if extra:
            st.markdown(extra, unsafe_allow_html=True)


def chat_to_text(chat):
    lines = [f"# {chat['title']}", ""]
    for m in chat["messages"]:
        who = "الطالب" if m.get("role") == "user" else "DarsAI"
        lines.append(f"[{who}] {m.get('content', '')}")
        lines.append("")
    return "\n".join(lines)


# ───────────────────────── الشريط الجانبي ─────────────────────────
st.sidebar.title("🛠️ DarsAI Admin")
default_root = find_data_root()
root = st.sidebar.text_input("مجلد البيانات (data)", value=default_root)
if st.sidebar.button("🔄 تحديث البيانات"):
    st.cache_data.clear()
    st.rerun()
st.sidebar.caption("اللوحة للقراءة فقط ولا تعدّل أي ملف. تتحدّث تلقائياً كل 15 ثانية.")
st.sidebar.warning("فيها محادثات المستخدمين: شغّلها على جهازك فقط ولا تنشرها.")

if not os.path.isdir(os.path.join(root, "users")):
    st.error(
        f"لم أجد مجلد `users` داخل: {root}\n\n"
        "شغّل اللوحة من مجلد المشروع الرئيسي، أو اكتب المسار الصحيح في الشريط الجانبي."
    )
    st.stop()

users = load_users(root)
tracks = load_tracks(root)
udf = users_dataframe(users)
qdf = questions_dataframe(users)

tab_over, tab_user, tab_q, tab_track = st.tabs(
    ["📊 نظرة عامة", "👤 المستخدمون", "💬 الأسئلة", "📚 دروس التخصص"]
)

# ───────────────────────── نظرة عامة ─────────────────────────
with tab_over:
    active = int((udf["الأسئلة"] > 0).sum()) if not udf.empty else 0
    total_q = int(udf["الأسئلة"].sum()) if not udf.empty else 0
    unanswered = int((qdf["الحالة"] != "أُجيب").sum()) if not qdf.empty else 0
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("كل المجلدات", len(users))
    c2.metric("مستخدمون سألوا فعلاً", active)
    c3.metric("إجمالي الأسئلة", total_q)
    c4.metric("بلا إجابة / لا أعرف", unanswered)
    c5.metric("ملفات رفعها المستخدمون", int(udf["ملفاته"].sum()) if not udf.empty else 0)

    st.markdown("#### المستخدمون")
    f1, f2 = st.columns([1, 2])
    hide_empty = f1.checkbox("إخفاء من لم يسأل ولم يرفع شيئاً", value=True)
    search = f2.text_input("بحث بالاسم أو المعرّف", "")
    view = udf.copy()
    if not view.empty:
        if hide_empty:
            view = view[(view["الأسئلة"] > 0) | (view["ملفاته"] > 0)]
        if search.strip():
            s = search.strip().lower()
            view = view[
                view["المستخدم"].str.lower().str.contains(s, regex=False)
                | view["المعرّف"].str.lower().str.contains(s, regex=False)
            ]
        view = view.sort_values("_ts", ascending=False).drop(columns="_ts")
    if view.empty:
        st.info("لا يوجد مستخدمون مطابقون.")
    else:
        show_df(view)
        top = view.sort_values("الأسئلة", ascending=False).head(10)
        if top["الأسئلة"].sum() > 0:
            st.markdown("#### الأسئلة لكل مستخدم (أعلى 10)")
            st.bar_chart(top.set_index("المستخدم")["الأسئلة"])
    st.caption(
        "ملاحظة: المعرّف (uid) عشوائي ولا يحوي بيانات شخصية؛ الاسم هو ما كتبه المستخدم بنفسه. "
        "كثرة المجلدات الفارغة طبيعية لأن كل فتح للرابط الأساسي قد ينشئ هوية مؤقتة."
    )

# ───────────────────────── المستخدمون ─────────────────────────
with tab_user:
    candidates = sorted(users, key=lambda u: u["mtime"], reverse=True)
    candidates = [u for u in candidates if count_questions(u) > 0 or user_files_count(u) > 0] or candidates
    if not candidates:
        st.info("لا يوجد مستخدمون بعد.")
    else:
        by_uid = {u["uid"]: u for u in candidates}
        uid_sel = st.selectbox(
            "اختر مستخدماً",
            options=list(by_uid),
            format_func=lambda x: f"{user_label(by_uid[x])} · {x} · {count_questions(by_uid[x])} سؤال",
        )
        u = by_uid[uid_sel]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("المحادثات", len(u["chats"]))
        m2.metric("الأسئلة", count_questions(u))
        m3.metric("ملفاته", user_files_count(u))
        m4.metric("آخر نشاط", fmt_time(u["mtime"]))
        st.caption(
            f"الاسم: {u['name'] or '—'} · المعرّف: {u['uid']} · "
            f"التخصص: {MAJOR_LABELS.get(u['major'], u['major'] or '—')}"
        )

        st.download_button(
            "⬇️ تحميل كل محادثات هذا المستخدم (JSON)",
            data=json.dumps(
                [{"title": c["title"], "messages": c["messages"]} for c in u["chats"]],
                ensure_ascii=False,
                indent=2,
            ),
            file_name=f"{u['uid']}_chats.json",
            mime="application/json",
        )

        shown = [c for c in u["chats"] if c["messages"] or c["files"]] or u["chats"]
        if not shown:
            st.info("لا توجد محادثات.")
        else:
            idx = st.selectbox(
                "اختر محادثة",
                options=range(len(shown)),
                format_func=lambda i: f"{shown[i]['title'] or 'بدون عنوان'}  ({len(shown[i]['messages'])} رسالة)",
            )
            chat = shown[idx]
            left, right = st.columns([3, 2])
            with left:
                st.markdown("##### المحادثة")
                if not chat["messages"]:
                    st.info("لا رسائل في هذه المحادثة.")
                for m in chat["messages"]:
                    render_message(m)
                st.download_button(
                    "⬇️ تحميل هذه المحادثة (نص)",
                    data=chat_to_text(chat),
                    file_name=f"{u['uid']}_{chat['id']}.txt",
                    key=f"dl_{u['uid']}_{chat['id']}",
                )
            with right:
                st.markdown("##### ملفات هذه المحادثة")
                if not chat["files"]:
                    st.caption("لم يرفع المستخدم ملفات هنا.")
                else:
                    fdf = pd.DataFrame(chat["files"]).rename(
                        columns={"file": "الملف", "chunks": "المقاطع", "pages": "الصفحات", "chars": "الأحرف"}
                    )
                    show_df(fdf)
                    fsel = st.selectbox("عرض محتوى ملف", [r["file"] for r in chat["files"]],
                                        key=f"fsel_{u['uid']}_{chat['id']}")
                    chunks = read_json(
                        os.path.join(root, "users", u["uid"], "chats", chat["id"], "chunks.json"), []
                    )
                    sel_chunks = [c for c in chunks if chunk_source(c) == fsel]
                    q = st.text_input("بحث داخل الملف", key=f"fq_{u['uid']}_{chat['id']}")
                    if q.strip():
                        sel_chunks = [c for c in sel_chunks if q.strip().lower() in chunk_text(c).lower()]
                    st.caption(f"{len(sel_chunks)} مقطع")
                    for c in sel_chunks[:25]:
                        with st.expander(f"صفحة {chunk_page(c)} · {len(chunk_text(c))} حرف"):
                            st.markdown(
                                f'<div class="msg-body" dir="auto">{html.escape(chunk_text(c))}</div>',
                                unsafe_allow_html=True,
                            )
                    if len(sel_chunks) > 25:
                        st.caption("عُرض أول 25 مقطعاً فقط؛ استعمل البحث لتضييق النتائج.")

# ───────────────────────── الأسئلة ─────────────────────────
with tab_q:
    if qdf.empty:
        st.info("لا توجد أسئلة بعد.")
    else:
        a, b, c = st.columns([2, 1, 1])
        text_q = a.text_input("بحث في نص السؤال", "")
        status_sel = b.selectbox("الحالة", ["الكل", "أُجيب", "لا أعرف", "بلا إجابة (فشل)"])
        mods = ["الكل"] + sorted(m for m in qdf["المادة"].unique() if m != "—")
        mod_sel = c.selectbox("المادة", mods)
        v = qdf
        if text_q.strip():
            v = v[v["السؤال"].str.lower().str.contains(text_q.strip().lower(), regex=False)]
        if status_sel != "الكل":
            v = v[v["الحالة"] == status_sel]
        if mod_sel != "الكل":
            v = v[v["المادة"] == mod_sel]
        st.caption(f"{len(v)} من {len(qdf)} سؤال")
        show_df(v)
        st.info(
            "الأسئلة بحالة «لا أعرف» أو «بلا إجابة» هي أفضل مؤشر على ما ينقص الدروس "
            "أو على مشاكل في الاسترجاع."
        )

# ───────────────────────── دروس التخصص ─────────────────────────
with tab_track:
    if not tracks:
        st.info("لا يوجد فهرس لدروس التخصص بعد.")
    for t in tracks:
        st.markdown(f"#### المسار: {t['track_id']}")
        rows = t["rows"]
        if not rows:
            st.warning("لا توجد ملفات على القرص ولا في الفهرس.")
            continue
        tdf = pd.DataFrame(rows)
        bad = tdf[tdf["الحالة"] != "✅ مفهرس"]
        k1, k2, k3 = st.columns(3)
        k1.metric("ملفات", int((tdf["الملف"].str.startswith("—") == False).sum()))
        k2.metric("مقاطع مفهرسة", int(tdf["المقاطع"].sum()))
        k3.metric("تحتاج انتباهاً", len(bad))
        if len(bad):
            st.warning(
                "ملفات غير مفهرسة أو غير متطابقة مع القرص. "
                "هذه غالباً سبب «لا توجد ملفات مطابقة» عند اختيار مادة؛ "
                "شغّل «فهرسة وحفظ دروس التخصص» من لوحة المالك."
            )
        if t["dups"]:
            st.warning("أسماء ملفات مكررة في أكثر من مادة (قد تتداخل في الفلترة): " + "، ".join(t["dups"]))
        mods = ["الكل"] + sorted(tdf["المادة"].unique())
        msel = st.selectbox("المادة", mods, key=f"tm_{t['uid']}")
        view = tdf if msel == "الكل" else tdf[tdf["المادة"] == msel]
        show_df(view)

        names = [r["الملف"] for r in rows if not str(r["الملف"]).startswith("—") and r["المقاطع"] > 0]
        if names:
            fsel = st.selectbox("عرض محتوى ملف مفهرس", names, key=f"tf_{t['uid']}")
            chunks = read_json(
                os.path.join(root, "users", t["uid"], "chats", t["uid"], "chunks.json"), []
            )
            sel = [c for c in chunks if chunk_source(c) == fsel]
            q = st.text_input("بحث داخل الملف", key=f"tq_{t['uid']}")
            if q.strip():
                sel = [c for c in sel if q.strip().lower() in chunk_text(c).lower()]
            st.caption(f"{len(sel)} مقطع")
            for c in sel[:25]:
                with st.expander(f"صفحة {chunk_page(c)} · {len(chunk_text(c))} حرف"):
                    st.markdown(
                        f'<div class="msg-body" dir="auto">{html.escape(chunk_text(c))}</div>',
                        unsafe_allow_html=True,
                    )