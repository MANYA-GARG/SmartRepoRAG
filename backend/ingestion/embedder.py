"""
Step 3: Convert each code chunk's text into an embedding vector.

An embedding model has been trained to output vectors where semantically
similar text ends up close together in vector space. Two functions that
both "do authentication" will have vectors close to each other, even if
one is named `login()` and the other `verify_credentials()` and they
share zero words in common. That's the property that lets our later
search work on meaning, not just keyword overlap.
"""

from sentence_transformers import SentenceTransformer

# We load the model once at import time, not inside a function.
# Loading a model from disk into memory takes real time (a few seconds).
# If we loaded it fresh for every single chunk, embedding 800 chunks
# would be unbearably slow. Loading once and reusing it is the correct
# pattern here.
_model = SentenceTransformer("all-MiniLM-L6-v2")


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """
    Takes the list of chunk dicts from chunker.py and adds an
    'embedding' field to each one, in place.

    Returns the same list, now enriched with embeddings.
    """
    # Pull out just the text — that's the only thing the model needs.
    texts = [chunk["text"] for chunk in chunks]

    print(f"Embedding {len(texts)} chunks...")

    # encode() can take a whole list at once and batches internally —
    # this is much faster than calling it once per chunk in a loop,
    # because the model can process multiple inputs in parallel.
    embeddings = _model.encode(texts, show_progress_bar=True)

    for chunk, embedding in zip(chunks, embeddings):
        # .tolist() converts from a numpy array to a plain Python list —
        # ChromaDB (step 4) expects plain lists, not numpy arrays.
        chunk["embedding"] = embedding.tolist()

    return chunks


if __name__ == "__main__":
    from clone import clone_repo
    from chunker import chunk_repo

    repo_path = clone_repo("https://github.com/psf/requests")
    chunks = chunk_repo(repo_path)

    # Just embed the first 5 chunks for a quick test — no need to wait
    # for all 807 while we're just checking this works.
    sample_chunks = chunks[:5]
    embedded = embed_chunks(sample_chunks)

    print("\n--- Result ---")
    first = embedded[0]
    print(f"Chunk: {first['name']}")
    print(f"Embedding length: {len(first['embedding'])}")
    print(f"First 5 numbers: {first['embedding'][:5]}")