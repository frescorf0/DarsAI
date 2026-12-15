import os
import warnings
from functools import lru_cache

from langchain_classic.chains.combine_documents import (
    create_stuff_documents_chain,
)
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from semantic_cache import lookup_cache, store_cache
from step1_chunking import DEFAULT_USER_ID
from step3_retrieval import retrieve, unique_sources

warnings.filterwarnings("ignore")
os.environ["TOKENIZERS_PARALLELISM"] = "false"

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
]

system_prompt = (
    "أنت مساعد دراسي ذكي. اعتمد على السياق التالي (مقاطع من ملفات المستخدم) "
    "للإجابة عن سؤاله. إذا وجدت في السياق معلومات متعلقة بالسؤال ولو جزئياً "
    "فأجب بها واشرحها بوضوح. ولا تكتب الجملة التالية إلا إذا لم تجد في السياق "
    "أي معلومة متعلقة بالسؤال، وعندها اكتبها حرفياً وحدها بدون أي إضافة: "
    "'لا أعرف بناءً على محتوى الملف'. "
    "السياق مأخوذ من ملفات المستخدم وقد يحتوي على أخطاء. إذا لاحظت أن معلومة "
    "أو تعريفاً فيه يبدو خاطئاً أو يخالف ما هو معروف، فاذكر ذلك بوضوح في "
    "إجابتك بعلامة ⚠️ مع ما تعرفه أنت عنها، ولا تقدمها كحقيقة مؤكدة. "
    "وإن لم تلاحظ أي خطأ فلا تضف أي تنبيه. "
    "إذا طُلب منك تلخيص أو محاور، اجعل النقاط مركزة ومباشرة دون إطالة زائدة. "
    "اذا طلب منك كتابة كود برمجي فقم بذلك مع شرح بسيط للفكرة ثم اكتب الكود مباشرة. "
    "اذا طلب منك شرح الكود البرمجي الذي كتبته انت او ادى شخص اخر، فقم بشرح الكود خطوة خطوة مع ذكر وظيفة كل سطر او مجموعة اسطر متقاربة بدون تكرار او حشو زائد. "
    "اكتب المتغيرات والرموز الرياضية مثل n أو n0 أو O(n) داخل نفس السطر دون تكرار ودون وضعها في سطر منفصل. "
    "اذا طلب منك اسمك، فقل له أن اسمك هو 'DarsAI'. "
    "أجب بنفس لغة السؤال، وكن دقيقاً ومباشراً.\n\n"
    "المحادثة السابقة (لفهم الأسئلة التي تحيل إلى ما سبق، مثل 'وما هو n0؟'، "
    "وليست مصدراً للمعلومات):\n{history}\n\n"
    "Context:\n{context}"
)

prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    ("human", "{input}"),
])


@lru_cache(maxsize=None)
def get_chain(model, api_key):
    llm = ChatGoogleGenerativeAI(
        model=model,
        temperature=0.3,
        max_retries=1,
        google_api_key=api_key,
    )
    return create_stuff_documents_chain(llm, prompt)


def _format_sources(docs) -> list[dict]:
    return [
        {"source": src, "page": page}
        for src, page in unique_sources(docs)
    ]


def stream_answer(
    question,
    docs,
    model=None,
    history="",
    chat_id=None,
    user_id=DEFAULT_USER_ID,
    use_cache=True,
    cache_meta=None,
):
    """
    يبث الإجابة تدريجياً، ويستفيد من Semantic Cache عند توفر chat_id وعدم وجود history.
    يمكن تمرير قاموس cache_meta ليتم تعبئته بمعلومات الإصابة والمصادر.
    """
    clean_history = (history or "").strip()
    can_use_cache = bool(use_cache and chat_id and not clean_history)

    if can_use_cache:
        cached = lookup_cache(chat_id=chat_id, query=question, user_id=user_id)
        if cached is not None:
            if isinstance(cache_meta, dict):
                cache_meta["from_cache"] = True
                cache_meta["similarity"] = cached.get("similarity")
                cache_meta["matched_question"] = cached.get("matched_question")
                cache_meta["sources"] = cached.get("sources", [])
            cached_text = cached.get("answer", "")
            if cached_text:
                yield cached_text
            return

    if isinstance(cache_meta, dict):
        cache_meta["from_cache"] = False
        cache_meta["similarity"] = None
        cache_meta["matched_question"] = None
        cache_meta["sources"] = _format_sources(docs)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")

    chain = get_chain(model or MODELS[0], api_key)
    payload = {
        "input": question,
        "context": docs,
        "history": clean_history or "(لا توجد)",
    }

    collected_chunks = []
    for piece in chain.stream(payload):
        if piece:
            collected_chunks.append(piece)
            yield piece

    full_answer = "".join(collected_chunks).strip()
    if can_use_cache and full_answer and full_answer != "لا أعرف بناءً على محتوى الملف":
        store_cache(
            chat_id=chat_id,
            query=question,
            answer=full_answer,
            sources=_format_sources(docs),
            user_id=user_id,
        )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("usage: python step4_rag_pipeline.py <chat_id> [user_id]")
        sys.exit(1)
    chat_id = sys.argv[1]
    cli_uid = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_USER_ID
    while True:
        query = input("\nسؤالك (اكتب exit للخروج): ").strip()
        if query.lower() in ("exit", "quit"):
            break
        if not query:
            continue

        # فحص الكاش أولاً قبل استدعاء retrieve لتوفير الوقت والموارد
        cached_hit = lookup_cache(chat_id=chat_id, query=query, user_id=cli_uid)
        print("\n--- الإجابة ---")
        if cached_hit is not None:
            print(f"[Cache HIT | similarity={cached_hit['similarity']}]")
            print(cached_hit["answer"])
            print("\n--- المصادر ---")
            for item in cached_hit.get("sources", []):
                print(f"{item.get('source')} | صفحة {item.get('page')}")
        else:
            docs = retrieve(query, chat_id, k=6, user_id=cli_uid)
            for piece in stream_answer(
                query,
                docs,
                chat_id=chat_id,
                user_id=cli_uid,
                use_cache=True,
            ):
                print(piece, end="", flush=True)
            print("\n\n--- المصادر ---")
            for src, page in unique_sources(docs):
                print(f"{src} | صفحة {page}")