"""
Step 5b: Take retrieved code chunks + the user's question, and ask
Gemini to generate a grounded answer with citations.

This is the "generation" half of RAG. Kept deliberately separate from
retriever.py -- retrieval finds the right code, generation explains it
in plain English. Two different jobs, two different files.
"""

import os
from dotenv import load_dotenv
from google import genai

# Loads variables from a .env file (in the backend/ folder) into the
# environment, so os.environ.get() below can find GEMINI_API_KEY without
# you having to type it into the terminal every session.
load_dotenv()

# The API key is read from an environment variable, never hardcoded in
# the file. This matters for two real reasons: (1) you never accidentally
# commit your secret key to GitHub, and (2) different people running this
# code use their own key without editing the source.
_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# We set a similarity threshold: if even the BEST retrieved chunk scores
# below this, we don't trust it enough to answer from. This is the direct
# implementation of "what do you do when retrieval confidence is low"
# from your interview report -- instead of letting the LLM guess from
# weak context, we admit we don't know.
#
# 0.15 turned out too strict on small/simple repos where even correct
# matches score lower. Lowered to 0.05 as a more permissive starting
# point -- tune this against your own eval set once you build one
# (see interview report Section 4). There's a real trade-off here:
# too high = refuses to answer things it actually could; too low =
# starts answering from weak, barely-related context.
# We set a similarity threshold: if even the BEST retrieved chunk scores
# below this, we don't trust it enough to answer from. This is the direct
# implementation of "what do you do when retrieval confidence is low"
# from your interview report -- instead of letting the LLM guess from
# weak context, we admit we don't know.
#
# IMPORTANT: this must stay a small POSITIVE number. Setting it very low
# or negative (e.g. -1.5) doesn't "fix" low scores -- it disables this
# check entirely, since real similarity scores rarely go that low. That
# defeats the entire point: the system would then confidently answer
# using whatever chunks it retrieved, even totally irrelevant ones,
# which is exactly the hallucination risk this threshold exists to catch.
CONFIDENCE_THRESHOLD = 0.05


def build_prompt(question: str, chunks: list[dict]) -> str:
    """
    Turn the retrieved chunks into a single text block the LLM can read,
    then wrap it with instructions. This is "prompt engineering" -- how
    we phrase these instructions directly affects answer quality.
    """
    context_blocks = []
    for chunk in chunks:
        # Labeling each block with its exact source is what lets the LLM
        # (and later, us) cite file/line numbers accurately instead of
        # inventing them.
        block = (
            f"[{chunk['file_path']} lines {chunk['start_line']}-{chunk['end_line']}, "
            f"{chunk['type']} '{chunk['name']}']\n"
            f"{chunk['text']}"
        )
        context_blocks.append(block)

    context = "\n\n---\n\n".join(context_blocks)

    prompt = f"""You are a code assistant answering questions about a specific codebase.

Answer the question using ONLY the code provided below. Do not use any outside knowledge about this library.
If the provided code does not fully answer the question, say so explicitly instead of guessing.
When you reference code, mention which file and function it came from.

CODE CONTEXT:
{context}

QUESTION:
{question}

ANSWER:"""

    return prompt


def generate_answer(question: str, chunks: list[dict], repo_id: str = None) -> dict:
    """
    The main entry point: given a question and its retrieved chunks,
    return a dict with the answer text and the sources used.

    If repo_id is given and the question looks "broad" (see
    is_broad_question in retriever.py), we fetch the repo-level summary
    chunk directly and put it first -- this is what lets "explain the
    whole repository" actually work, instead of failing to match any
    single function chunk no matter how retrieval is tuned.
    """
    if repo_id:
        from retriever import is_broad_question, get_summary_chunk
        if is_broad_question(question):
            summary = get_summary_chunk(repo_id)
            if summary:
                # Put the summary first so it anchors the LLM's answer,
                # but keep a couple of the normally-retrieved chunks too
                # in case the question also wants specific detail.
                #
                # We filter out any "summary" type chunks from the
                # normal results first -- otherwise, since the summary
                # chunk is also stored as a regular chunk, it can show
                # up TWICE: once here (deliberately, similarity forced
                # to 1.0) and once from ordinary top-k search (with
                # whatever real, usually much lower, similarity it
                # happened to score).
                other_chunks = [c for c in chunks if c.get("type") != "summary"]
                chunks = [summary] + other_chunks[:3]
    if not chunks:
        return {
            "answer": "I couldn't find relevant code in this repository to answer that question confidently.",
            "sources": [],
        }

    top_score = chunks[0]["similarity"]
    print(f"[DEBUG] Top similarity score: {top_score:.3f} (threshold: {CONFIDENCE_THRESHOLD})")

    if top_score < CONFIDENCE_THRESHOLD:
        return {
            "answer": "I couldn't find relevant code in this repository to answer that question confidently.",
            "sources": [],
        }

    prompt = build_prompt(question, chunks)

    # Using the "latest" alias instead of a specific pinned version
    # (e.g. "gemini-2.5-flash") on purpose. Google's model lineup moves
    # fast -- models get deprecated or restricted to existing users only,
    # exactly what happened to us twice already while building this.
    # This alias always points to whatever the current stable Flash
    # model is, so this specific problem won't recur. Trade-off worth
    # knowing for an interview: a pinned version is more predictable
    # (won't silently change behavior), the "latest" alias is more
    # resilient to deprecation -- we're choosing resilience here since
    # this is a learning project, not a production system with strict
    # behavior guarantees.
    response = _client.models.generate_content(
        model="gemini-flash-latest",
        contents=prompt,
    )

    return {
        "answer": response.text,
        "sources": [
            {
                "file_path": c["file_path"],
                "name": c["name"],
                "start_line": c["start_line"],
                "end_line": c["end_line"],
                "similarity": round(c["similarity"], 3),
                "text": c["text"],
            }
            for c in chunks
        ],
    }


if __name__ == "__main__":
    import sys
    sys.path.append("..")
    from ingestion.clone import get_repo_id
    from retriever import search_chunks

    repo_id = get_repo_id("https://github.com/psf/requests")
    question = "how does the library handle sending a request with a timeout?"

    chunks = search_chunks(question, repo_id, k=5)
    result = generate_answer(question, chunks)

    print("ANSWER:\n")
    print(result["answer"])
    print("\nSOURCES:")
    for s in result["sources"]:
        print(f"  {s['file_path']} :: {s['name']} (lines {s['start_line']}-{s['end_line']}) — similarity {s['similarity']}")