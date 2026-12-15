import os
import re

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from step4_rag_pipeline import MODELS

TITLE_PROMPT = (
    "اكتب عنواناً قصيراً جداً (من 2 إلى 4 كلمات، وبحد أقصى 30 حرفاً) يلخص "
    "موضوع هذه المحادثة. اكتبه بلغة السؤال، بدون علامات تنصيص ولا نقطة ولا شرح. "
    "اكتب العنوان فقط.\n\n"
    "السؤال: {question}\n\n"
    "بداية الإجابة: {answer}"
)

_EDGE_CHARS = "\"'«»“”‘’`*#"
_END_PUNCT = ".،,؛;:!؟?… "
_PROMPT_TEMPLATE = ChatPromptTemplate.from_messages([("human", TITLE_PROMPT)])
_PARSER = StrOutputParser()


def _trim(line):
    prev = None
    while prev != line:
        prev = line
        line = line.strip().strip(_EDGE_CHARS).rstrip(_END_PUNCT).strip()
    return line


def clean_title(text, max_len=32):
    if not isinstance(text, str) or not text.strip():
        return None
    line = _trim(text.strip().splitlines()[0])
    line = _trim(re.sub(r"^(العنوان|عنوان|Title)\s*[:：]\s*", "", line, flags=re.I))
    if not line:
        return None
    if len(line) > max_len:
        cut = line[:max_len]
        line = _trim(cut.rsplit(" ", 1)[0] if " " in cut else cut)
    return line or None


def generate_title(question, answer):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    payload = {"question": (question or "")[:300], "answer": (answer or "")[:600]}
    for model in MODELS[:2]:
        try:
            llm = ChatGoogleGenerativeAI(
                model=model,
                temperature=0.2,
                max_retries=1,
                google_api_key=api_key,
            )
            title = clean_title((_PROMPT_TEMPLATE | llm | _PARSER).invoke(payload))
            if title:
                return title
        except Exception:
            continue
    return None