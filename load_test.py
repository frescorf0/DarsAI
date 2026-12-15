import argparse
import csv
import html
import json
import os
import re
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

QUESTIONS = [
    "لخص أهم محاور الدرس",
    "ما هي التعريفات الأساسية؟",
    "اشرح مفهوم diagramme de classe",
    "what are the main requirements?",
    "quels sont les principes de la conception ?",
    "ما الفرق بين الوراثة والتركيب؟",
    "اشرح دورة حياة المشروع",
    "ما هي مراحل تطوير البرمجيات؟",
]

DEFAULT_EVAL_DATASET = [
    {
        "id": "q1",
        "module": "GL",
        "question": "ما الفرق بين المتطلبات الوظيفية والمتطلبات غير الوظيفية؟",
        "expected": {"source": "", "pages": []},
    },
    {
        "id": "q2",
        "module": "SE",
        "question": "ما الفرق بين العملية (Process) والخيط (Thread) من حيث الذاكرة والموارد؟",
        "expected": {"source": "", "pages": []},
    },
    {
        "id": "q3",
        "module": "ACA",
        "question": "اشرح مفهوم الحد العلوي (Upper Bound) والترميز المقارب O(n)",
        "expected": {"source": "", "pages": []},
    },
]


def pct(values, p):
    values = sorted(values)
    idx = min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))
    return values[idx]


def _extract_json_object(text: str) -> dict:
    if not text:
        return {}
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", text.strip(), flags=re.IGNORECASE)
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _doc_text(doc) -> str:
    if isinstance(doc, dict):
        return str(doc.get("content") or doc.get("page_content") or doc.get("text") or "")
    return str(getattr(doc, "page_content", "") or getattr(doc, "content", "") or doc)


def _doc_meta(doc) -> dict:
    if isinstance(doc, dict):
        meta = doc.get("metadata")
        return meta if isinstance(meta, dict) else doc
    meta = getattr(doc, "metadata", None)
    return meta if isinstance(meta, dict) else {}


def _doc_source(doc) -> str:
    meta = _doc_meta(doc)
    return str(meta.get("source") or meta.get("file") or meta.get("filename") or meta.get("module") or "")


def _doc_page(doc):
    meta = _doc_meta(doc)
    for key in ("page_number", "page", "page_num"):
        if key in meta and meta[key] is not None:
            try:
                return int(meta[key])
            except Exception:
                return meta[key]
    return None


def _get_candidate_models() -> list[str]:
    models = [os.getenv("DARSAI_EVAL_MODEL", "").strip()]
    try:
        from step4_rag_pipeline import MODELS as pipeline_models  # type: ignore

        if isinstance(pipeline_models, (list, tuple)):
            models.extend(str(m).strip() for m in pipeline_models if str(m).strip())
    except Exception:
        pass
    for fallback in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"):
        models.append(fallback)
    deduped = []
    for m in models:
        if m and m not in deduped:
            deduped.append(m)
    return deduped


def _call_gemini_judge(prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY غير مضبوط في متغيرات البيئة.")
    models = _get_candidate_models()
    last_err = None

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI  # type: ignore

        for model_name in models:
            try:
                llm = ChatGoogleGenerativeAI(
                    model=model_name,
                    temperature=0.0,
                    max_retries=1,
                    google_api_key=api_key,
                )
                resp = llm.invoke(prompt)
                content = getattr(resp, "content", resp)
                if isinstance(content, list):
                    content = "".join(
                        part.get("text", "") if isinstance(part, dict) else str(part)
                        for part in content
                    )
                txt = str(content or "").strip()
                if txt:
                    return txt
            except Exception as exc:  # noqa: BLE001
                last_err = exc
    except Exception as exc:  # noqa: BLE001
        last_err = exc

    raise RuntimeError(f"تعذر استدعاء Gemini للتقييم: {last_err}")


def _call_rag_answer(question: str, docs: list, history: str = "") -> str:
    """يستدعي stream_answer من step4_rag_pipeline ويجمع المقاطع النصية."""
    try:
        from step4_rag_pipeline import stream_answer  # type: ignore

        chunks = []
        for piece in stream_answer(question, docs, history=history):
            chunks.append(str(piece))
        joined = "".join(chunks).strip()
        if joined:
            return joined
    except Exception:
        pass

    context_blocks = []
    for idx, d in enumerate(docs, 1):
        src = _doc_source(d) or "غير معروف"
        pg = _doc_page(d)
        pg_str = str(pg) if pg is not None else "-"
        context_blocks.append(f"[مقطع {idx} | مصدر: {src} | صفحة: {pg_str}]\n{_doc_text(d)[:1500]}")

    prompt = (
        "أجب عن سؤال الطالب اعتماداً على المقاطع المرفقة فقط دون إضافة معلومات خارجية.\n"
        "إذا لم تجد في السياق أي معلومة متعلقة بالسؤال فاكتب حرفياً: لا أعرف بناءً على محتوى الملف.\n\n"
        f"السؤال: {question}\n\n"
        "المقاطع:\n" + "\n\n".join(context_blocks)
    )
    return _call_gemini_judge(prompt)


def _judge_context_relevance(question: str, docs: list) -> list[int]:
    if not docs:
        return []
    items = [{"index": i, "content": _doc_text(d)[:1200]} for i, d in enumerate(docs, 1)]
    prompt = (
        "أنت مقيم أنظمة RAG. قيّم هل كل مقطع مفيد للإجابة عن السؤال (1 = مفيد، 0 = غير مفيد).\n"
        'أعد JSON فقط بالشكل: {"relevance": [1, 0, ...]} بطول يساوي عدد المقاطع.\n\n'
        f"السؤال: {question}\n"
        f"المقاطع: {json.dumps(items, ensure_ascii=False)}"
    )
    parsed = _extract_json_object(_call_gemini_judge(prompt))
    rel = parsed.get("relevance")
    if isinstance(rel, list) and len(rel) == len(docs):
        return [1 if int(bool(int(x))) else 0 for x in rel]
    return [0] * len(docs)


def _compute_context_precision_ap(relevance: list[int]) -> tuple[float, float, float]:
    """يحسب Precision@k و Context Precision (AP) و MRR المبني على الملاءمة (Relevance MRR)."""
    if not relevance:
        return 0.0, 0.0, 0.0
    k = len(relevance)
    precision_at_k = sum(relevance) / k
    relevant_seen = 0
    prec_sum = 0.0
    first_rel_rank = None
    for rank, is_rel in enumerate(relevance, start=1):
        if is_rel:
            if first_rel_rank is None:
                first_rel_rank = rank
            relevant_seen += 1
            prec_sum += relevant_seen / rank
    context_precision = (prec_sum / relevant_seen) if relevant_seen > 0 else 0.0
    rel_mrr = (1.0 / first_rel_rank) if first_rel_rank is not None else 0.0
    return precision_at_k, context_precision, rel_mrr


def _judge_faithfulness(question: str, answer: str, docs: list) -> float:
    if not answer.strip() or not docs:
        return 0.0
    context_text = "\n---\n".join(_doc_text(d)[:1200] for d in docs)
    prompt = (
        "أنت مقيم Faithfulness في أنظمة RAG.\n"
        "قسّم الإجابة إلى ادعاءات/جمل أساسية، واحسب نسبة الادعاءات المدعومة صراحةً أو ضمناً بالمقاطع فقط.\n"
        'أعد JSON فقط بالشكل: {"supported": 2, "total": 3, "faithfulness": 0.67}\n\n'
        f"السؤال: {question}\n"
        f"الإجابة: {answer}\n"
        f"المقاطع المسترجعة:\n{context_text}"
    )
    parsed = _extract_json_object(_call_gemini_judge(prompt))
    if "faithfulness" in parsed:
        try:
            return max(0.0, min(1.0, float(parsed["faithfulness"])))
        except Exception:
            pass
    try:
        sup = float(parsed.get("supported", 0))
        tot = float(parsed.get("total", 0))
        if tot > 0:
            return max(0.0, min(1.0, sup / tot))
    except Exception:
        pass
    return 0.0


def _compute_expected_metrics(docs: list, expected: dict | None, k: int) -> dict | None:
    if not isinstance(expected, dict):
        return None
    exp_source = str(expected.get("source") or "").strip().lower()
    exp_pages = set()
    if isinstance(expected.get("pages"), list):
        for p in expected["pages"]:
            try:
                exp_pages.add(int(p))
            except Exception:
                pass
    if expected.get("page") is not None:
        try:
            exp_pages.add(int(expected["page"]))
        except Exception:
            pass
    if not exp_source and not exp_pages:
        return None

    top_docs = docs[:k]
    matched_ranks = []
    matched_pages = set()
    for idx, d in enumerate(top_docs, start=1):
        src = _doc_source(d).strip().lower()
        pg = _doc_page(d)
        src_ok = (not exp_source) or (exp_source in src) or (src in exp_source)
        pg_ok = (not exp_pages) or (pg in exp_pages)
        if src_ok and pg_ok:
            matched_ranks.append(idx)
            if pg is not None:
                matched_pages.add(pg)

    hit_at_k = 1.0 if matched_ranks else 0.0
    mrr = (1.0 / matched_ranks[0]) if matched_ranks else 0.0
    recall_at_k = (len(matched_pages) / len(exp_pages)) if exp_pages else hit_at_k
    return {"hit_at_k": hit_at_k, "mrr": mrr, "recall_at_k": recall_at_k}


def _pct_badge(val):
    if val is None:
        return "<span class='badge muted'>—</span>"
    pct_val = round(float(val) * 100)
    cls = "good" if pct_val >= 75 else ("warn" if pct_val >= 50 else "bad")
    return f"<span class='badge {cls}'>{pct_val}%</span>"


def _write_csv_report(csv_path: str, results: list):
    fieldnames = [
        "id",
        "module",
        "question",
        "num_docs",
        "retrieval_ms",
        "precision_at_k",
        "context_precision",
        "relevance_mrr",
        "relevant_chunks_count",
        "relevance_pattern",
        "faithfulness",
        "hit_at_k",
        "mrr",
        "recall_at_k",
        "sources",
        "answer_preview",
    ]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            exp = r.get("expected_metrics") or {}
            rel_list = r.get("relevance") or []
            writer.writerow(
                {
                    "id": r.get("id", ""),
                    "module": r.get("module", ""),
                    "question": r.get("question", ""),
                    "num_docs": r.get("num_docs", 0),
                    "retrieval_ms": r.get("retrieval_ms", ""),
                    "precision_at_k": r.get("precision_at_k", ""),
                    "context_precision": r.get("context_precision", ""),
                    "relevance_mrr": r.get("relevance_mrr", ""),
                    "relevant_chunks_count": sum(rel_list) if rel_list else 0,
                    "relevance_pattern": "".join(str(x) for x in rel_list),
                    "faithfulness": r.get("faithfulness", ""),
                    "hit_at_k": exp.get("hit_at_k", ""),
                    "mrr": exp.get("mrr", ""),
                    "recall_at_k": exp.get("recall_at_k", ""),
                    "sources": " ; ".join(r.get("sources") or []),
                    "answer_preview": (r.get("answer") or "").replace("\n", " ")[:300],
                }
            )


def _write_html_report(html_path: str, summary: dict, results: list, k: int, uid: str, chat: str):
    cards = [
        ("الأسئلة المقيّمة", str(summary.get("evaluated_questions", len(results))), "accent"),
        (f"Precision@{k}", f"{round(summary.get('avg_precision_at_k', 0) * 100)}%", "good"),
        ("Context Precision (AP)", f"{round(summary.get('avg_context_precision', 0) * 100)}%", "good"),
        ("Relevance MRR", f"{summary.get('avg_relevance_mrr', 0):.2f}", "info"),
        ("متوسط زمن الاسترجاع", f"{summary.get('avg_retrieval_ms', 0):.0f} ms", "accent"),
        (
            "Faithfulness",
            f"{round(summary['avg_faithfulness'] * 100)}%"
            if summary.get("avg_faithfulness") is not None
            else "متخطّى (تركيز استرجاع)",
            "info",
        ),
    ]
    if "avg_hit_at_k" in summary:
        cards.append((f"Hit@{k}", f"{round(summary['avg_hit_at_k'] * 100)}%", "good"))
    if "avg_mrr" in summary:
        cards.append(("Expected MRR", f"{summary['avg_mrr']:.2f}", "info"))
    if "avg_recall_at_k" in summary:
        cards.append((f"Recall@{k}", f"{round(summary['avg_recall_at_k'] * 100)}%", "good"))

    cards_html = "".join(
        f"""
        <div class="kpi-card {tone}">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(val)}</div>
        </div>
        """
        for label, val, tone in cards
    )

    rows_html = []
    for r in results:
        exp = r.get("expected_metrics") or {}
        ans_text = (r.get("answer") or "").strip()
        srcs_list = r.get("sources") or []
        srcs_html = "<br>".join(html.escape(s) for s in srcs_list) if srcs_list else "<span class='muted'>—</span>"
        rel_list = r.get("relevance") or []
        rel_pills = "".join(
            f"<span class='mini-pill {'rel-1' if x == 1 else 'rel-0'}' title='مقطع {idx}: {'مفيد' if x == 1 else 'غير مفيد'}'>#{idx}:{x}</span>"
            for idx, x in enumerate(rel_list, start=1)
        ) or "<span class='muted'>—</span>"

        chunks_detail = r.get("chunks_preview") or []
        chunks_html = (
            "<details><summary>المقاطع المسترجعة (" + str(len(chunks_detail)) + ")</summary><div class='answer-box'>"
            + html.escape("\n\n".join(chunks_detail))
            + "</div></details>"
            if chunks_detail
            else "<span class='muted'>لا توجد مقاطع</span>"
        )

        ans_block = (
            f"<details><summary>عرض الإجابة</summary><div class='answer-box'>{html.escape(ans_text)}</div></details>"
            if ans_text
            else "<span class='muted'>متخطّى (--skip-faithfulness)</span>"
        )

        hit_cell = (
            _pct_badge(exp.get("hit_at_k"))
            if "hit_at_k" in exp
            else "<span class='badge muted'>—</span>"
        )
        mrr_cell = (
            f"<span class='mono'>{exp['mrr']:.2f}</span>"
            if "mrr" in exp
            else "<span class='muted'>—</span>"
        )

        rows_html.append(
            f"""
            <tr>
                <td class="mono">{html.escape(str(r.get("id", "")))}</td>
                <td><span class="tag">{html.escape(str(r.get("module") or "عام"))}</span></td>
                <td class="q-cell">{html.escape(str(r.get("question", "")))}</td>
                <td class="src-cell">{srcs_html}</td>
                <td class="num">{r.get("retrieval_ms", 0):.0f} ms</td>
                <td><div class="rel-wrap">{rel_pills}</div></td>
                <td>{_pct_badge(r.get("precision_at_k"))}</td>
                <td>{_pct_badge(r.get("context_precision"))}</td>
                <td>{_pct_badge(r.get("faithfulness"))}</td>
                <td>{hit_cell}</td>
                <td>{mrr_cell}</td>
                <td>{chunks_html}<br>{ans_block}</td>
            </tr>
            """
        )

    doc_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>تقرير تقييم الاسترجاع وجودة DarsAI</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131b31;
    --panel-2: #192440;
    --border: rgba(255,255,255,0.09);
    --text: #eef2ff;
    --muted: #94a3b8;
    --accent: #6366f1;
    --good: #10b981;
    --warn: #f59e0b;
    --bad: #ef4444;
    --info: #38bdf8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 32px 20px 60px;
    font-family: "Segoe UI", Tahoma, Arial, sans-serif;
    background: radial-gradient(circle at top right, #1b274b, var(--bg) 55%);
    color: var(--text);
    line-height: 1.6;
  }}
  .container {{ max-width: 1360px; margin: 0 auto; }}
  .header {{
    background: linear-gradient(135deg, rgba(99,102,241,0.18), rgba(16,185,129,0.10));
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 24px 28px;
    margin-bottom: 24px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
  }}
  .header h1 {{ margin: 0 0 6px; font-size: 1.65rem; }}
  .header p {{ margin: 0; color: var(--muted); font-size: 0.95rem; }}
  .meta-pill {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 0.85rem;
    color: var(--muted);
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 14px;
    margin-bottom: 24px;
  }}
  .kpi-card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 18px 20px;
    border-top: 4px solid var(--accent);
  }}
  .kpi-card.good {{ border-top-color: var(--good); }}
  .kpi-card.info {{ border-top-color: var(--info); }}
  .kpi-label {{ color: var(--muted); font-size: 0.88rem; margin-bottom: 6px; }}
  .kpi-value {{ font-size: 1.65rem; font-weight: 700; }}
  .table-wrap {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 18px;
    overflow-x: auto;
  }}
  table {{ width: 100%; border-collapse: collapse; min-width: 1120px; }}
  th, td {{
    padding: 13px 12px;
    text-align: right;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
    font-size: 0.9rem;
  }}
  th {{
    background: var(--panel-2);
    color: #cbd5e1;
    font-weight: 600;
    position: sticky;
    top: 0;
  }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: rgba(255,255,255,0.02); }}
  .q-cell {{ max-width: 230px; font-weight: 500; }}
  .src-cell {{ max-width: 200px; font-size: 0.8rem; color: #cbd5e1; }}
  .num, .mono {{ font-family: ui-monospace, Consolas, monospace; }}
  .tag {{
    display: inline-block;
    padding: 2px 9px;
    border-radius: 999px;
    background: rgba(99,102,241,0.18);
    color: #a5b4fc;
    font-size: 0.78rem;
  }}
  .rel-wrap {{ display: flex; flex-wrap: wrap; gap: 4px; max-width: 150px; }}
  .mini-pill {{
    display: inline-block;
    padding: 1px 6px;
    border-radius: 6px;
    font-family: ui-monospace, Consolas, monospace;
    font-size: 0.75rem;
  }}
  .mini-pill.rel-1 {{ background: rgba(16,185,129,0.20); color: #6ee7b7; }}
  .mini-pill.rel-0 {{ background: rgba(239,68,68,0.16); color: #fca5a5; }}
  .badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-weight: 600;
    font-size: 0.82rem;
  }}
  .badge.good {{ background: rgba(16,185,129,0.16); color: #6ee7b7; }}
  .badge.warn {{ background: rgba(245,158,11,0.16); color: #fcd34d; }}
  .badge.bad  {{ background: rgba(239,68,68,0.16); color: #fca5a5; }}
  .badge.muted {{ background: rgba(148,163,184,0.14); color: var(--muted); }}
  details summary {{
    cursor: pointer;
    color: #93c5fd;
    font-size: 0.83rem;
    user-select: none;
  }}
  .answer-box {{
    margin-top: 6px;
    padding: 10px 12px;
    background: rgba(11,16,32,0.75);
    border: 1px solid var(--border);
    border-radius: 10px;
    font-size: 0.83rem;
    color: #e2e8f0;
    white-space: pre-wrap;
    max-width: 360px;
    max-height: 240px;
    overflow-y: auto;
  }}
  .footer {{
    margin-top: 20px;
    text-align: center;
    color: var(--muted);
    font-size: 0.82rem;
  }}
</style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>تقرير تقييم الاسترجاع وجودة DarsAI</h1>
        <p>تحليل دقة الاسترجاع، ترتيب المقاطع المسترجعة، المصادر، وزمن البحث في الفهرس</p>
      </div>
      <div class="meta-pill">
        <div><strong>UID:</strong> <span class="mono">{html.escape(str(uid))}</span></div>
        <div><strong>Chat:</strong> <span class="mono">{html.escape(str(chat))}</span> | <strong>Top-K:</strong> <span class="mono">{k}</span></div>
      </div>
    </div>

    <div class="kpi-grid">
      {cards_html}
    </div>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>المادة</th>
            <th>السؤال</th>
            <th>المصادر المسترجعة</th>
            <th>زمن البحث</th>
            <th>ملاءمة المقاطع</th>
            <th>Precision@{k}</th>
            <th>Context Precision</th>
            <th>Faithfulness</th>
            <th>Hit@{k}</th>
            <th>MRR</th>
            <th>المقاطع والإجابة</th>
          </tr>
        </thead>
        <tbody>
          {"".join(rows_html)}
        </tbody>
      </table>
    </div>

    <div class="footer">تم توليد التقرير آلياً بواسطة DarsAI — load_test.py</div>
  </div>
</body>
</html>
"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(doc_html)


def run_init_dataset(path: str):
    if os.path.exists(path):
        print(f"الملف {path} موجود بالفعل.")
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(DEFAULT_EVAL_DATASET, f, ensure_ascii=False, indent=2)
    print(f"تم إنشاء ملف التقييم التجريبي: {path}")


def run_eval_mode(args):
    if not os.path.exists(args.dataset):
        print(f"لم يتم العثور على {args.dataset}. شغّل أولاً: python load_test.py --init-dataset")
        return

    with open(args.dataset, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    if not isinstance(dataset, list) or not dataset:
        print("ملف مجموعة الأسئلة فارغ أو غير صالح.")
        return

    if args.module:
        target_mod = args.module.strip().lower()
        dataset = [it for it in dataset if str(it.get("module") or "").strip().lower() == target_mod]
        if not dataset:
            print(f"لا توجد أسئلة مطابقة للمادة: {args.module}")
            return

    if args.limit > 0:
        dataset = dataset[: args.limit]

    print("تحميل المكتبات والنموذج للتقييم ...")
    from step3_retrieval import retrieve, unique_sources  # type: ignore

    results = []
    for i, item in enumerate(dataset):
        qid = item.get("id") or f"q{i+1}"
        mod = str(item.get("module") or "").strip()
        question = item.get("question", "").strip()
        if not question:
            continue
        expected = item.get("expected")

        print(f"[{i+1}/{len(dataset)}] تقييم الاسترجاع ({qid}): {question}")
        t_ret = time.perf_counter()
        docs = retrieve(question, args.chat, k=args.k, user_id=args.uid)
        retrieval_ms = (time.perf_counter() - t_ret) * 1000.0
        docs = list(docs)[: args.k] if docs else []

        try:
            formatted_sources = [f"{s} (ص.{p})" for s, p in unique_sources(docs)]
        except Exception:
            formatted_sources = [
                f"{_doc_source(d) or '؟'} (ص.{_doc_page(d) if _doc_page(d) is not None else '؟'})"
                for d in docs
            ]

        chunks_preview = []
        for idx_d, d in enumerate(docs, start=1):
            src_d = _doc_source(d) or "؟"
            pg_d = _doc_page(d)
            pg_lbl = str(pg_d) if pg_d is not None else "؟"
            txt_d = _doc_text(d).strip().replace("\r", " ")
            chunks_preview.append(f"[{idx_d}] {src_d} (ص.{pg_lbl}):\n{txt_d[:350]}")

        relevance = _judge_context_relevance(question, docs)
        prec_at_k, ctx_prec, rel_mrr = _compute_context_precision_ap(relevance)
        exp_metrics = _compute_expected_metrics(docs, expected, args.k)

        faith = None
        answer = ""
        if not args.skip_faithfulness:
            answer = _call_rag_answer(question, docs)
            faith = _judge_faithfulness(question, answer, docs)

        row = {
            "id": qid,
            "module": mod,
            "question": question,
            "num_docs": len(docs),
            "retrieval_ms": round(retrieval_ms, 1),
            "relevance": relevance,
            "precision_at_k": round(prec_at_k, 4),
            "context_precision": round(ctx_prec, 4),
            "relevance_mrr": round(rel_mrr, 4),
            "faithfulness": round(faith, 4) if faith is not None else None,
            "expected_metrics": exp_metrics,
            "sources": formatted_sources,
            "chunks_preview": chunks_preview,
            "answer": answer,
        }
        results.append(row)

        if args.delay > 0 and i < len(dataset) - 1:
            time.sleep(args.delay)

    if not results:
        print("لا توجد نتائج تقييم صالحة.")
        return

    avg_prec = statistics.mean(r["precision_at_k"] for r in results)
    avg_ctx_prec = statistics.mean(r["context_precision"] for r in results)
    avg_rel_mrr = statistics.mean(r["relevance_mrr"] for r in results)
    avg_ret_ms = statistics.mean(r["retrieval_ms"] for r in results)
    avg_faith = (
        statistics.mean(r["faithfulness"] for r in results if r["faithfulness"] is not None)
        if not args.skip_faithfulness
        else None
    )

    exp_rows = [r["expected_metrics"] for r in results if r["expected_metrics"]]
    summary = {
        "evaluated_questions": len(results),
        "avg_retrieval_ms": round(avg_ret_ms, 1),
        "avg_precision_at_k": round(avg_prec, 4),
        "avg_context_precision": round(avg_ctx_prec, 4),
        "avg_relevance_mrr": round(avg_rel_mrr, 4),
        "avg_faithfulness": round(avg_faith, 4) if avg_faith is not None else None,
    }
    if exp_rows:
        summary["avg_hit_at_k"] = round(statistics.mean(x["hit_at_k"] for x in exp_rows), 4)
        summary["avg_mrr"] = round(statistics.mean(x["mrr"] for x in exp_rows), 4)
        summary["avg_recall_at_k"] = round(statistics.mean(x["recall_at_k"] for x in exp_rows), 4)

    base, _ = os.path.splitext(args.output)
    json_path = args.output if args.output.lower().endswith(".json") else f"{base}.json"
    csv_path = args.csv_output or f"{base}.csv"
    html_path = args.html_output or f"{base}.html"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "details": results}, f, ensure_ascii=False, indent=2)

    _write_csv_report(csv_path, results)
    _write_html_report(html_path, summary, results, args.k, args.uid, args.chat)

    print("\nاكتمل التقييم. تم حفظ التقارير خارج التيرمنال:")
    print(f"  - تقرير HTML مرئي: {os.path.abspath(html_path)}")
    print(f"  - ملف CSV جدولي:   {os.path.abspath(csv_path)}")
    print(f"  - ملف JSON تفصيلي: {os.path.abspath(json_path)}")


def run_load_mode(args):
    print("تحميل المكتبات والنموذج ...")
    from step3_retrieval import retrieve  # type: ignore

    t0 = time.perf_counter()
    docs = retrieve(QUESTIONS[0], args.chat, k=args.k, user_id=args.uid)
    cold = time.perf_counter() - t0
    if not docs:
        print(f"لا يوجد فهرس للمستخدم {args.uid} / المحادثة {args.chat}. اضبط --uid و --chat.")
        return

    latencies = []
    errors = []
    lock = threading.Lock()

    def worker(i):
        for r in range(args.rounds):
            q = QUESTIONS[(i + r) % len(QUESTIONS)]
            s = time.perf_counter()
            try:
                retrieve(q, args.chat, k=args.k, user_id=args.uid)
            except Exception as e:  # noqa: BLE001
                with lock:
                    errors.append(repr(e))
                continue
            d = time.perf_counter() - s
            with lock:
                latencies.append(d)

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.users) as ex:
        list(ex.map(worker, range(args.users)))
    total = time.perf_counter() - start

    summary = {
        "cold_start_sec": round(cold, 2),
        "initial_docs": len(docs),
        "users": args.users,
        "rounds": args.rounds,
        "successful_requests": len(latencies),
        "failed_requests": len(errors),
        "p50_ms": round(statistics.median(latencies) * 1000, 0) if latencies else None,
        "p95_ms": round(pct(latencies, 95) * 1000, 0) if latencies else None,
        "max_ms": round(max(latencies) * 1000, 0) if latencies else None,
        "throughput_rps": round(len(latencies) / total, 2) if total > 0 else 0.0,
        "errors_sample": errors[:5],
    }

    base, _ = os.path.splitext(args.load_output)
    load_json = args.load_output if args.load_output.lower().endswith(".json") else f"{base}.json"
    with open(load_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\nاكتمل اختبار الحمل. تم حفظ النتائج في:")
    print(f"  - {os.path.abspath(load_json)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=10, help="عدد المستخدمين المتزامنين")
    ap.add_argument("--rounds", type=int, default=5, help="عدد الأسئلة لكل مستخدم")
    ap.add_argument("--uid", default="", help="معرف المستخدم (الافتراضي من step1_chunking)")
    ap.add_argument("--chat", default="track_cs_se_y3", help="معرف المحادثة أو الفهرس")
    ap.add_argument("--k", type=int, default=4, help="عدد المقاطع المسترجعة")

    ap.add_argument("--init-dataset", action="store_true", help="إنشاء ملف eval_set.json مبدئي")
    ap.add_argument("--eval", action="store_true", help="تشغيل التقييم الآلي بأسلوب RAGAS")
    ap.add_argument("--dataset", default="eval_set.json", help="مسار ملف الأسئلة المرجعية")
    ap.add_argument("--module", default="", help="تصفية الأسئلة حسب المادة (مثل GL أو SE أو ACA)")
    ap.add_argument("--output", default="eval_report.json", help="مسار حفظ تقرير التقييم JSON")
    ap.add_argument("--csv-output", default="", help="مسار حفظ تقرير CSV")
    ap.add_argument("--html-output", default="", help="مسار حفظ تقرير HTML")
    ap.add_argument("--load-output", default="load_report.json", help="مسار حفظ نتائج اختبار الحمل")
    ap.add_argument("--limit", type=int, default=0, help="تحديد عدد الأسئلة للتقييم (0 = الكل)")
    ap.add_argument("--delay", type=float, default=0.0, help="فاصل زمني بالثواني بين الأسئلة")
    ap.add_argument(
        "--skip-faithfulness",
        action="store_true",
        help="تقييم الاسترجاع فقط دون توليد إجابة أو فحص Faithfulness",
    )

    args = ap.parse_args()
    if not args.uid:
        try:
            from step1_chunking import DEFAULT_USER_ID  # type: ignore

            args.uid = DEFAULT_USER_ID
        except Exception:
            args.uid = "track_cs_se_y3"

    if args.init_dataset:
        run_init_dataset(args.dataset)
        return

    if args.eval:
        run_eval_mode(args)
        return

    run_load_mode(args)


if __name__ == "__main__":
    main()