"""
Step 5a: Given a natural-language question, find the most relevant
code chunks from a repo's Chroma collection.

This is the "retrieval" half of RAG (Retrieval-Augmented Generation).
The "generation" half (calling the LLM) happens in generator.py, kept
as a separate file on purpose -- retrieval and generation are two
genuinely different concerns, and separating them makes each one easier
to test and reason about on its own. If someone asks in an interview
"how would you improve retrieval without touching the LLM prompt?",
this separation is exactly why that's easy to do here.
"""

import sys
import os

# So this file can import from the ingestion/ folder (embedder.py, store.py)
# even though it lives in a different folder (query/). Without this,
# Python wouldn't know where to find those modules.
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "ingestion"))

from embedder import embed_chunks
from store import get_collection


def get_summary_chunk(repo_id: str) -> dict | None:
    """
    Fetch the repo-level summary chunk directly, by metadata filter,
    instead of relying on similarity search to happen to find it. This
    is "query routing" -- for broad questions, we don't trust ranking
    to surface the one chunk that actually answers them; we go get it
    on purpose.
    """
    collection = get_collection(repo_id)
    results = collection.get(where={"type": "summary"})

    if not results["ids"]:
        return None

    return {
        "text": results["documents"][0],
        "file_path": results["metadatas"][0]["file_path"],
        "name": results["metadatas"][0]["name"],
        "type": "summary",
        "start_line": 0,
        "end_line": 0,
        "similarity": 1.0,  # we fetched it directly and deliberately -- treat it as fully trusted
    }


# Two word groups instead of exact phrases. A question counts as
# "broad" if it mentions the REPO/PROJECT as a whole AND uses SUMMARY-
# style language -- in any order, any phrasing. This is more robust
# than matching fixed phrases like "explain the repo": it also catches
# "explain the summary of the repo", "can you summarize this project",
# "what's this codebase about", etc., which fixed-phrase matching missed.
REPO_WORDS = ["repo", "repository", "project", "codebase"]
SUMMARY_WORDS = [
    "overview", "architecture", "summary", "summarize", "summarise",
    "workflow", "organized", "organised", "structure", "explain",
    "describe", "walk me through", "what does", "purpose of",
]


def is_broad_question(question: str) -> bool:
    q = question.lower()
    mentions_repo = any(word in q for word in REPO_WORDS)
    mentions_summary_intent = any(word in q for word in SUMMARY_WORDS)
    return mentions_repo and mentions_summary_intent


def search_chunks(question: str, repo_id: str, k: int = 5) -> list[dict]:
    """
    Embed the question, search the repo's collection for the k most
    similar chunks, and return them with their metadata + similarity info.
    """
    # We reuse embed_chunks() from step 3, but it expects a list of chunk
    # dicts (since that's what the ingestion pipeline works with). We
    # fake a single "chunk" containing just the question text so we can
    # reuse the exact same embedding logic -- the question MUST be
    # embedded with the same model as the code, or their vectors would
    # live in different, incomparable spaces.
    fake_chunk = [{"text": question}]
    embedded = embed_chunks(fake_chunk)
    question_embedding = embedded[0]["embedding"]

    collection = get_collection(repo_id)

    # query() is Chroma's similarity search. n_results=k asks for the
    # top k closest matches. Chroma returns results as parallel lists
    # (same structure as how we stored them), wrapped in one more list
    # because Chroma technically supports batching multiple queries at
    # once -- we're only sending one question, so we index [0] everywhere.
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=k,
    )

    chunks = []
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for doc_text, meta, distance in zip(documents, metadatas, distances):
        chunks.append({
            "text": doc_text,
            "file_path": meta["file_path"],
            "name": meta["name"],
            "type": meta["type"],
            "start_line": meta["start_line"],
            "end_line": meta["end_line"],
            # Chroma returns DISTANCE (lower = more similar), not
            # similarity score directly. We convert it here so the rest
            # of our code can think in terms of "higher = better match",
            # which is more intuitive.
            "similarity": 1 - distance,
        })

    return chunks


if __name__ == "__main__":
    from clone import get_repo_id

    repo_id = get_repo_id("https://github.com/psf/requests")

    question = "how does the library handle sending a request with a timeout?"
    print(f"Question: {question}\n")

    results = search_chunks(question, repo_id, k=3)

    for i, chunk in enumerate(results, 1):
        print(f"--- Match {i} (similarity: {chunk['similarity']:.3f}) ---")
        print(f"{chunk['file_path']} :: {chunk['name']} (lines {chunk['start_line']}-{chunk['end_line']})")
        print(chunk["text"][:150])
        print()