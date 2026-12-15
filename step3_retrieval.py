from step1_chunking import DEFAULT_USER_ID
from step2_embeddings import load_index


def retrieve(question, chat_id, k=4, user_id=DEFAULT_USER_ID):
    vector_store = load_index(chat_id, user_id)
    if vector_store is None:
        return []
    return vector_store.similarity_search(question, k=k)


def unique_sources(docs):
    seen = set()
    sources = []
    for doc in docs:
        key = (
            doc.metadata.get("source", "؟"),
            doc.metadata.get("page_number", "؟"),
        )
        if key not in seen:
            seen.add(key)
            sources.append(key)
    return sources


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("usage: python step3_retrieval.py <chat_id> [user_id]")
    else:
        cli_uid = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_USER_ID
        docs = retrieve("Information about the course", sys.argv[1], user_id=cli_uid)
        for i, doc in enumerate(docs, 1):
            print(f"\n===== {i} =====")
            print("source:", doc.metadata.get("source"), "| page:", doc.metadata.get("page_number"))
            print(doc.page_content[:400])