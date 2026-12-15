# DarsAI — مساعد دراسي ذكي | AI Study Assistant

[العربية](#العربية) · [English](#english)

---

## English

DarsAI is a Streamlit study assistant built on Retrieval-Augmented Generation (RAG). Students ask questions about their course material (PDF / PowerPoint lessons) and get answers grounded in those documents, with sources.

### Features
- **RAG pipeline**: chunking → multilingual embeddings → FAISS vector search → cross-encoder reranking → answer generation with Google Gemini.
- **Shared course tracks**: lessons organised by module, available to all users.
- **Personal uploads**: each user can upload their own PDF/PPTX files (with page limits) and chat with them.
- **Scanned / visual content**: OCR (Tesseract) and visual reading of figures.
- **Semantic cache** to avoid repeated LLM calls for similar questions.
- **Multiple chats per user**, automatic chat titles, streaming answers with a stop button.
- **Arabic / English interface** (RTL support).
- **Owner mode** for managing shared lessons, plus a local **admin dashboard** (`admin.py`).
- **Evaluation & load testing**: `eval_set.json` and `load_test.py`.

### Project structure
| File | Role |
|---|---|
| `step1_chunking.py` | Reads PDF/PPTX, splits into chunks, page counting |
| `step2_embeddings.py` | Embeddings + FAISS index building |
| `step3_retrieval.py` | Retrieval of relevant chunks |
| `reranker.py` | Cross-encoder reranking |
| `step4_rag_pipeline.py` | Full RAG chain with Gemini |
| `step5_app.py` | Streamlit app (main entry point) |
| `auth_session.py` | Anonymous user identity, cookies, owner login, rate-limited login |
| `quota.py` | Daily question limits per user / IP / global |
| `semantic_cache.py` | Semantic answer cache |
| `track_manager.py` | Shared course tracks |
| `visual_reader.py` | OCR / figure reading |
| `title_generator.py` | Chat titles |
| `i18n.py`, `ui_styles.py` | Translations and styling |
| `admin.py` | Read-only admin dashboard (local use only) |
| `eval_set.json`, `load_test.py` | Quality evaluation and load testing |

### Requirements
- Python 3.10+
- A Google Gemini API key
- (Optional) Tesseract OCR installed on the system for scanned documents

### Quick start
```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env        # fill in your values
export $(grep -v '^#' .env | xargs)   # or set the variables however you prefer
export DARSAI_OWNER=1 DARSAI_ENV=development          # local development only

streamlit run step5_app.py
```
The first run downloads the embedding and reranker models, so it takes a while.

### Configuration (environment variables)
| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Gemini API key (**required**) | — |
| `DARSAI_OWNER_PASSWORD` | Owner password | — |
| `DARSAI_OWNER_LOGIN_NAME` | Secret name that triggers owner login | disabled |
| `DARSAI_PRO_TOKEN` | Token for pro access | — |
| `DARSAI_ADMIN_PASSWORD` | Password for `admin.py` | — |
| `DARSAI_ENV` | `production` disables local-owner shortcuts | — |
| `DARSAI_OWNER` | `1` = treat local requests as owner (**dev only**) | off |
| `DARSAI_ALLOW_URL_UID` | Accept `?uid=` in URL (**not recommended**) | off |
| `DARSAI_COOKIE_SECURE` | `0` to disable `Secure` cookies (local HTTP only) | on |
| `DARSAI_BEHIND_PROXY` | Trust `X-Forwarded-For` from a reverse proxy | on |
| `DARSAI_MAX_QUESTION_CHARS` | Max question length | 1500 |
| `DARSAI_DAILY_PER_USER` | Questions/day per user | 40 |
| `DARSAI_DAILY_PER_IP` | Questions/day per IP | 120 |
| `DARSAI_DAILY_GLOBAL` | Questions/day overall | 1500 |
| `DARSAI_MAX_CHATS` | Max chats per user | 20 |
| `DARSAI_MAX_PAGES` | Max pages per uploaded file | 150 |
| `DARSAI_DATA` | Data directory | `data/` |

### Adding course material
Place lesson files under `data/tracks/<track>/pdfs/<MODULE>/` and index them from the owner interface. **Do not commit `data/`** — it contains user data and possibly copyrighted material.

### Deployment (production)
1. Set `DARSAI_ENV=production` and all secrets as environment variables (never in code).
2. Run Streamlit bound to localhost: `streamlit run step5_app.py --server.address 127.0.0.1`.
3. Put Caddy in front (see `Caddyfile`): automatic HTTPS, HSTS and other security headers. Replace `your-domain.com`.
4. Schedule backups: `0 3 * * * /path/to/backup.sh` and test a restore.
5. Run `admin.py` only locally or behind a VPN.
6. Set a spending limit/alert on your Gemini API key in Google AI Studio / Cloud Billing.

### Security notes
- No SQL database: data is stored as JSON files, so SQL injection / RLS do not apply.
- User identity is a random server-issued ID stored in a cookie; it is never shown in URLs.
- Owner/pro cookies are HMAC-signed and expire.
- Login attempts are rate-limited per IP; questions are capped per user, IP and globally.
- Errors are logged server-side and never shown to users.
- Keep dependencies updated: `pip-audit`, Dependabot (`.github/dependabot.yml`).

### Evaluation & load testing
```bash
python load_test.py      # see the script header for options
```
`eval_set.json` contains the question set used to measure retrieval/answer quality.

### Contributing
Issues and pull requests are welcome. Never include API keys, `.env` files, or user data in a commit.

### License
Released under the MIT License (see `LICENSE`). Course material remains the property of its owners.

---

## العربية

**DarsAI** مساعد دراسي مبني بـ Streamlit وتقنية RAG: يرفع الطالب دروسه (PDF أو PowerPoint) ويسأل عنها، فيجيبه النموذج اعتماداً على محتوى الدروس مع ذكر المصادر.

### المميزات
- خط RAG كامل: تقطيع ← تضمينات متعددة اللغات ← بحث FAISS ← إعادة ترتيب ← إجابة عبر Gemini.
- مسارات دراسية مشتركة مقسمة حسب المقياس.
- رفع ملفات شخصية (بحدّ أقصى للصفحات) والمحادثة معها.
- قراءة الصور والمستندات الممسوحة (OCR).
- ذاكرة دلالية مؤقتة لتقليل استدعاءات النموذج.
- محادثات متعددة، عناوين تلقائية، بث الإجابة مع زر إيقاف.
- واجهة بالعربية والإنجليزية.
- وضع المالك ولوحة إدارة محلية (`admin.py`).
- مجموعة تقييم (`eval_set.json`) واختبار ضغط (`load_test.py`).

### التشغيل السريع
```bash
git clone https://github.com/<اسم-المستخدم>/<اسم-المستودع>.git
cd <اسم-المستودع>
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # املأ القيم
streamlit run step5_app.py
```
للتطوير المحلي فقط: `DARSAI_OWNER=1` و`DARSAI_ENV=development`. **لا تستعملهما في الإنتاج.**

### ملاحظات مهمة
- لا ترفع `.env` ولا مجلد `data/` إلى GitHub أبداً (فيه بيانات المستخدمين وملفات دروس قد تكون محمية بحقوق النشر).
- ضع حدّ إنفاق وتنبيهاً لمفتاح Gemini من Google AI Studio.
- للنشر: Caddy للـ HTTPS (ملف `Caddyfile`)، نسخ احتياطي عبر `backup.sh`، وشغّل `admin.py` محلياً فقط.
- جميع المتغيرات وشرحها في الجدول الإنجليزي أعلاه وفي `.env.example`.
