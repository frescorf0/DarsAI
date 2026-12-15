"""
نصوص واجهة DarsAI بلغتين (العربية والإنجليزية).

لإضافة لغة جديدة (مثلاً الفرنسية): أضف مفتاحاً "fr" داخل كل عنصر في STRINGS،
وأضف "fr" إلى SUPPORTED_LANGS.
"""

SUPPORTED_LANGS = ("ar", "en")
DEFAULT_LANG = "ar"  # عند غياب لغة المتصفح

# كل مفتاح: {"ar": ..., "en": ...}. العناصر المتغيرة تُكتب {name} وتُملأ عبر tr(key, lang, name=...).
STRINGS = {
    # ── عام ──
    "app_tagline": {
        "ar": "اسأل ملفاتك الدراسية واحصل على إجابات مع المصدر",
        "en": "Ask your study files and get answers with sources",
    },
    "thinking": {"ar": "جاري التفكير", "en": "Thinking"},
    "stopped": {"ar": "⏹ تم إيقاف الإجابة", "en": "⏹ Answer stopped"},
    "verify_note": {
        "ar": "⚠️ هذه المعلومات مأخوذة من ملفاتك وقد تحتوي على أخطاء، فلا تعتمد عليها دون تحقق، وابحث عنها بنفسك في مصدر موثوق.",
        "en": "⚠️ This information comes from your files and may contain errors. Don't rely on it without checking, and verify it in a trusted source.",
    },
    "queue_wait": {
        "ar": "⏳ هناك طلبات قيد المعالجة حالياً، أنت في قائمة الانتظار وسنبدأ إجابتك فور توفر دورك...",
        "en": "⏳ Other requests are being processed. You're in the queue, and we'll start your answer as soon as it's your turn...",
    },
    "track_cs": {
        "ar": "إعلام آلي – هندسة برمجيات (سنة ثالثة)",
        "en": "Computer Science – Software Engineering (3rd year)",
    },
    "track_other": {"ar": "تخصص آخر", "en": "Other major"},
    "example_1": {"ar": "لخّص لي أهم محاور الدرس", "en": "Summarize the main points of the lesson"},
    "example_2": {
        "ar": "ما هي التعريفات الأساسية في الدرس؟",
        "en": "What are the key definitions in the lesson?",
    },
    "example_3": {
        "ar": "اشرح لي أهم مفهوم في هذا الفصل",
        "en": "Explain the most important concept in this chapter",
    },
    "new_chat": {"ar": "محادثة جديدة", "en": "New chat"},
    "back_to_top": {"ar": "العودة للأعلى", "en": "Back to top"},
    "lang_switch": {"ar": "🌐 English", "en": "🌐 العربية"},
    "retry": {"ar": "🔄 إعادة إرسال السؤال", "en": "🔄 Resend question"},

    # ── المصادر ──
    "page_abbr": {"ar": "ص", "en": "p."},
    "list_sep": {"ar": "، ", "en": ", "},
    "more_sources": {"ar": " · +{n} أخرى", "en": " · +{n} more"},
    "module_badge": {"ar": "🎯 المادة: ", "en": "🎯 Module: "},

    # ── الشريط الجانبي ──
    "user_default": {"ar": "مستخدم", "en": "User"},
    "track_line": {"ar": "🎓 المسار: {label}", "en": "🎓 Track: {label}"},
    "owner_logout": {"ar": "🚪 الخروج من وضع المالك", "en": "🚪 Exit owner mode"},
    "edit_profile": {"ar": "✏️ تعديل التخصص أو الاسم", "en": "✏️ Edit major or name"},
    "major": {"ar": "التخصص", "en": "Major"},
    "name_optional": {"ar": "الاسم (اختياري)", "en": "Name (optional)"},
    "name_example": {"ar": "مثال: أحمد", "en": "e.g. Ahmed"},
    "save": {"ar": "حفظ البيانات", "en": "Save"},
    "new_chat_btn": {"ar": "➕ محادثة جديدة", "en": "➕ New chat"},
    "chats": {"ar": "المحادثات", "en": "Chats"},
    "delete_chat": {"ar": "حذف المحادثة", "en": "Delete chat"},
    "track_lessons": {
        "ar": "📘 دروس التخصص الجاهزة ({n})",
        "en": "📘 Ready major lessons ({n})",
    },
    "no_track_lessons": {"ar": "لم تُضف دروس جاهزة بعد.", "en": "No ready lessons added yet."},
    "my_files": {
        "ar": "📎 ملفاتي في هذه المحادثة ({n}/{max})",
        "en": "📎 My files in this chat ({n}/{max})",
    },
    "chunks_n": {"ar": "{n} قطعة", "en": "{n} chunks"},
    "delete_file": {"ar": "حذف الملف", "en": "Delete file"},
    "no_files": {
        "ar": "لا توجد ملفات مرفوعة في هذه المحادثة (الحد: {max} ملفات · {mb} MB).",
        "en": "No files uploaded in this chat (limit: {max} files · {mb} MB).",
    },
    "clear_chat": {"ar": "🧹 مسح رسائل المحادثة", "en": "🧹 Clear chat messages"},

    # ── إدارة المالك ──
    "admin_title": {"ar": "🛠️ إدارة دروس التخصص الجاهزة", "en": "🛠️ Manage ready major lessons"},
    "admin_pick_mod": {
        "ar": "اختر المادة للملفات المرفوعة",
        "en": "Choose the module for uploaded files",
    },
    "admin_new_mod_opt": {"ar": "➕ مادة جديدة...", "en": "➕ New module..."},
    "admin_new_mod_label": {
        "ar": "اسم / رمز المادة الجديدة (مثال: BDD أو GL)",
        "en": "New module name / code (e.g. BDD or GL)",
    },
    "admin_upload": {
        "ar": "ارفع ملفات PDF أو PPTX إلى مادة ({mod})",
        "en": "Upload PDF or PPTX files to module ({mod})",
    },
    "admin_index_btn": {"ar": "فهرسة وحفظ دروس التخصص", "en": "Index and save major lessons"},
    "admin_indexing": {"ar": "جاري فهرسة دروس التخصص...", "en": "Indexing major lessons..."},
    "admin_indexed": {
        "ar": "تمت فهرسة {done} من أصل {total} ملف.",
        "en": "Indexed {done} of {total} files.",
    },
    "admin_delete_track": {"ar": "حذف من دروس التخصص", "en": "Remove from major lessons"},

    # ── دخول المالك ──
    "owner_enter": {"ar": "##### 🔐 أدخل كلمة السر", "en": "##### 🔐 Enter the password"},
    "owner_pw": {"ar": "كلمة السر", "en": "Password"},
    "owner_remember": {
        "ar": "تذكّر هذا الجهاز (30 يوماً)",
        "en": "Remember this device (30 days)",
    },
    "owner_go": {"ar": "دخول", "en": "Enter"},
    "owner_locked": {
        "ar": "محاولات كثيرة خاطئة. حاول بعد {n} ثانية.",
        "en": "Too many failed attempts. Try again in {n} seconds.",
    },
    "owner_bad": {
        "ar": "كلمة السر غير صحيحة. المحاولات المتبقية: {n}",
        "en": "Wrong password. Attempts left: {n}",
    },

    # ── بطاقة الترحيب ──
    "hello_name": {"ar": "أهلاً {name} 👋", "en": "Hello {name} 👋"},
    "hello": {"ar": "أهلاً بك 👋", "en": "Welcome 👋"},
    "w_track_title": {"ar": "دروس تخصصك جاهزة", "en": "Your major's lessons are ready"},
    "w_t1": {"ar": "اختر المادة", "en": "Pick a module"},
    "w_t1d": {
        "ar": "من شريط نطاق البحث، أو اتركه تلقائياً",
        "en": "From the search scope bar, or leave it on auto",
    },
    "w_ask": {"ar": "اسأل", "en": "Ask"},
    "w_t2d": {
        "ar": "اكتب سؤالك أو اختر أحد الاقتراحات",
        "en": "Type your question or pick a suggestion",
    },
    "w_verify": {"ar": "تحقّق", "en": "Verify"},
    "w_t3d": {
        "ar": "اقرأ الإجابة مع المصدر والصفحة",
        "en": "Read the answer with its source and page",
    },
    "w_tag_attach": {
        "ar": "💡 يمكنك أيضاً إرفاق ملفاتك الخاصة بأيقونة الإرفاق",
        "en": "💡 You can also attach your own files with the attach icon",
    },
    "w_files_title": {"ar": "ملفاتك جاهزة للأسئلة", "en": "Your files are ready for questions"},
    "w_files_sub": {
        "ar": "{n} قطعة مفهرسة في هذه المحادثة",
        "en": "{n} chunks indexed in this chat",
    },
    "w_f1d": {"ar": "اكتب سؤالك بأي لغة", "en": "Type your question in any language"},
    "w_read": {"ar": "اقرأ", "en": "Read"},
    "w_f2d": {"ar": "الإجابة تأتي من ملفاتك فقط", "en": "Answers come from your files only"},
    "w_f3d": {"ar": "راجع المصدر ورقم الصفحة", "en": "Check the source and page number"},
    "w_start_title": {"ar": "لنبدأ بملفاتك الدراسية", "en": "Let's start with your study files"},
    "w_start_sub": {"ar": "أرفق ملفاً ثم اطرح سؤالك", "en": "Attach a file, then ask your question"},
    "w_s1": {"ar": "أرفق ملفاً", "en": "Attach a file"},
    "w_s1d": {
        "ar": "اضغط أيقونة الإرفاق بجانب صندوق الكتابة",
        "en": "Click the attach icon next to the input box",
    },
    "w_s2": {"ar": "انتظر الفهرسة", "en": "Wait for indexing"},
    "w_s2d": {
        "ar": "تستغرق ثوانٍ، وأكثر للملفات الممسوحة",
        "en": "Takes seconds, longer for scanned files",
    },
    "w_s3d": {"ar": "واحصل على إجابة مع المصدر", "en": "And get an answer with its source"},
    "w_tag_types": {"ar": "📄 PDF و PPTX", "en": "📄 PDF and PPTX"},
    "w_tag_max": {"ar": "حتى {n} ملفات", "en": "Up to {n} files"},
    "w_tag_size": {"ar": "{mb} MB للملف", "en": "{mb} MB per file"},
    "w_tag_img": {"ar": "🖼️ نقرأ الصور داخل الملفات", "en": "🖼️ We read images inside files"},

    # ── شاشة التسجيل الأول ──
    "onb_title": {"ar": "أهلاً بك في DarsAI 👋", "en": "Welcome to DarsAI 👋"},
    "onb_sub": {
        "ar": "اختر مسارك لنجهّز لك التجربة الأنسب، ويمكنك تغييره لاحقاً من الشريط الجانبي.",
        "en": "Choose your track so we can tailor the experience. You can change it later from the sidebar.",
    },
    "onb_name_label": {"ar": "الاسم", "en": "Name"},
    "onb_name_ph": {"ar": "✏️ اسمك (اختياري)", "en": "✏️ Your name (optional)"},
    "onb_cs_title": {"ar": "إعلام آلي – هندسة برمجيات", "en": "Computer Science – Software Engineering"},
    "onb_cs_sub": {"ar": "سنة ثالثة", "en": "3rd year"},
    "onb_cs_l1": {"ar": "دروس جاهزة ومفهرسة مسبقاً", "en": "Ready, pre-indexed lessons"},
    "onb_cs_l2": {"ar": "اختيار المادة التي تسأل عنها", "en": "Choose the module you ask about"},
    "onb_cs_l3": {"ar": "ويمكنك رفع ملفاتك أيضاً", "en": "You can upload your own files too"},
    "onb_other_title": {"ar": "تخصص آخر", "en": "Other major"},
    "onb_other_sub": {"ar": "ملفاتك أنت", "en": "Your own files"},
    "onb_other_l1": {"ar": "ارفع PDF أو PPTX الخاصة بك", "en": "Upload your own PDF or PPTX"},
    "onb_other_l2": {"ar": "اسأل عنها واحصل على المصدر", "en": "Ask about them and get sources"},
    "onb_other_l3": {"ar": "محادثات منفصلة لكل مادة", "en": "A separate chat for each subject"},
    "onb_start": {"ar": "ابدأ بهذا المسار", "en": "Start with this track"},

    # ── نطاق البحث والمحادثة ──
    "scope_title": {"ar": "🎯 نطاق البحث", "en": "🎯 Search scope"},
    "scope_hint": {
        "ar": "اترك الاختيار فارغاً ليحدد DarsAI المادة من سؤالك",
        "en": "Leave empty and DarsAI will detect the module from your question",
    },
    "scope_label": {"ar": "نطاق البحث", "en": "Search scope"},
    "scope_all": {"ar": "📚 كل المواد", "en": "📚 All modules"},
    "scope_auto": {"ar": "🤖 تلقائي", "en": "🤖 Auto"},
    "examples_title": {"ar": "##### جرّب أحد هذه الأسئلة", "en": "##### Try one of these questions"},
    "chat_placeholder": {
        "ar": "اسأل عن دروسك أو أرفق ملف PDF أو PPTX ...",
        "en": "Ask about your lessons or attach a PDF or PPTX file ...",
    },
    "indexing_files": {"ar": "جاري فهرسة الملفات ...", "en": "Indexing files ..."},
    "stop_btn": {"ar": "⏹ إيقاف الإجابة", "en": "⏹ Stop answer"},
    "no_api_key": {
        "ar": "الخدمة غير متاحة مؤقتاً. حاول لاحقاً.",
        "en": "The service is temporarily unavailable. Please try again later.",
    },
    "question_too_long": {
        "ar": "السؤال طويل جداً (الحد الأقصى {max} حرف). اختصره وأعد المحاولة.",
        "en": "Your question is too long (max {max} characters). Shorten it and try again.",
    },
    "quota_user": {
        "ar": "وصلت إلى الحد اليومي من الأسئلة. عُد غداً.",
        "en": "You've reached today's question limit. Come back tomorrow.",
    },
    "quota_ip": {
        "ar": "تم تجاوز الحد اليومي من هذا الاتصال. عُد غداً.",
        "en": "The daily limit for this connection has been reached. Come back tomorrow.",
    },
    "quota_global": {
        "ar": "الخدمة وصلت إلى سعتها اليومية. حاول غداً.",
        "en": "The service has reached its daily capacity. Please try again tomorrow.",
    },
    "too_many_chats": {
        "ar": "وصلت إلى الحد الأقصى للمحادثات ({max}). احذف محادثة قديمة أولاً.",
        "en": "You've reached the maximum number of chats ({max}). Delete an old one first.",
    },
    "file_too_many_pages": {
        "ar": "⛔ **{name}**: عدد الصفحات ({pages}) يتجاوز الحد المسموح ({max}).",
        "en": "⛔ **{name}**: page count ({pages}) exceeds the allowed maximum ({max}).",
    },
    "file_failed": {
        "ar": "⚠️ **{name}**: تعذّرت معالجة الملف.",
        "en": "⚠️ **{name}**: the file could not be processed.",
    },
    "no_docs": {
        "ar": "لا توجد ملفات مطابقة في هذه المحادثة أو المادة المختارة.",
        "en": "No matching files in this chat or the selected module.",
    },
    "rate_limit": {
        "ar": "تم الوصول إلى الحد المؤقت للطلبات، انتظر بضع ثوانٍ ثم أعد المحاولة.",
        "en": "Request limit reached. Wait a few seconds and try again.",
    },
    "gemini_fail": {
        "ar": "تعذّر الحصول على إجابة من Gemini. قد يكون الموديل مزدحماً، أعد المحاولة بعد قليل.",
        "en": "Couldn't get an answer from Gemini. The model may be busy; try again shortly.",
    },

    # ── نتائج رفع الملفات ──
    "file_too_big": {
        "ar": "⛔ **{name}**: حجم الملف ({size:.1f} MB) يتجاوز الحد الأقصى المسموح ({max} MB).",
        "en": "⛔ **{name}**: file size ({size:.1f} MB) exceeds the maximum allowed ({max} MB).",
    },
    "file_limit": {
        "ar": "⛔ **{name}**: تم الوصول إلى الحد الأقصى لعدد الملفات في المحادثة ({max} ملفات).",
        "en": "⛔ **{name}**: reached the maximum number of files per chat ({max}).",
    },
    "file_indexed": {
        "ar": "✅ **{name}**: تمت فهرسة {n} قطعة",
        "en": "✅ **{name}**: indexed {n} chunks",
    },
    "file_empty": {
        "ar": "⚠️ **{name}**: لم أجد أي نص في الملف",
        "en": "⚠️ **{name}**: couldn't find any text in the file",
    },
}


def detect_browser_lang(accept_language):
    """يختار لغة الواجهة من ترويسة Accept-Language: أول لغة مدعومة حسب الأفضلية."""
    header = (accept_language or "").strip()
    if not header:
        return DEFAULT_LANG
    ranked = []
    for pos, part in enumerate(header.split(",")):
        piece = part.strip()
        if not piece:
            continue
        tag, _, params = piece.partition(";")
        q = 1.0
        params = params.strip()
        if params.startswith("q="):
            try:
                q = float(params[2:])
            except ValueError:
                q = 0.0
        ranked.append((-q, pos, tag.strip().lower().split("-")[0]))
    for _q, _pos, primary in sorted(ranked):
        if primary in SUPPORTED_LANGS:
            return primary
    return "en"  # لغة غير مدعومة (مثل الفرنسية): الإنجليزية أعم


def tr(key, lang, **kwargs):
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(lang) or entry.get(DEFAULT_LANG) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return text
    return text
