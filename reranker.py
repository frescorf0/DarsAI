# reranker.py
import threading
from functools import lru_cache

_rerank_lock = threading.Lock()
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
# ملاحظة: للأسئلة العربية/الفرنسية/المتعددة اللغات جرّب أيضاً: "BAAI/bge-reranker-v2-m3"


@lru_cache(maxsize=1)
def _load_reranker():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANKER_MODEL)


def rerank_docs(question, docs, top_n=5):
    if not docs or len(docs) <= top_n:
        return docs

    pairs = [(question, doc.page_content) for doc in docs]
    with _rerank_lock:
        model = _load_reranker()
        scores = model.predict(pairs)

    ranked = sorted(zip(scores, docs), key=lambda item: item[0], reverse=True)
    return [doc for _score, doc in ranked[:top_n]]