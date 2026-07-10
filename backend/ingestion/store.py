"""
Step 4: Store chunks (text + embedding + metadata) in ChromaDB.

ChromaDB is a vector database — a database built specifically to store
vectors and search them by similarity, not exact match. We give it three
things per chunk:
  1. The embedding (so it can do similarity search)
  2. The original text (so we can actually show the code later)
  3. Metadata (file path, line numbers, etc. — so we can cite the source)
"""

import chromadb
import os

# PersistentClient means Chroma saves data to disk at this path, so it
# survives between runs. If we used chromadb.Client() instead (no path),
# everything would live only in memory and vanish the moment the script
# ends — useless for a real tool where you ingest once, query later.
#
# Path is relative to wherever this script is run from (the ingestion
# folder), so the database lands in backend/chroma_db/ — works the same
# on any machine, not tied to one person's folder structure.
# Path is built from THIS FILE's location, not from wherever the
# terminal happens to be standing when a script runs. Using a plain
# relative path like "../chroma_db" resolves differently depending on
# your current working directory -- it worked when running store.py
# directly from the ingestion/ folder, but broke once main.py (running
# from backend/) imported this same file, because "../chroma_db" then
# meant a completely different, empty folder. Building the path from
# __file__ makes it consistent no matter where a script is launched from.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_client = chromadb.PersistentClient(path=os.path.join(_THIS_DIR, "..", "chroma_db"))


def get_collection(repo_id: str):
    """
    A "collection" in Chroma is like a table in a normal database.
    We create one collection PER repo (named after its repo_id), so
    that searching repo A never accidentally returns results from repo B.
    This is the direct implementation of the "scope queries to a repo"
    answer from your interview prep report.

    embedding_function=None is important: by default, Chroma tries to
    load its own built-in embedding model (via onnxruntime) so it can
    embed things for you automatically. We don't want or need that —
    we already generate our own embeddings with sentence-transformers.
    """
    return _client.get_or_create_collection(name=f"repo_{repo_id}", embedding_function=None)


def store_chunks(chunks: list[dict], repo_id: str):
    """
    Save a list of embedded chunks into this repo's Chroma collection.
    """
    collection = get_collection(repo_id)

    # Chroma wants four parallel lists, all the same length and same order:
    ids = []           # unique string ID per chunk
    embeddings = []     # the vectors
    documents = []       # the original text
    metadatas = []        # everything else (file_path, line numbers, name, type)

    for i, chunk in enumerate(chunks):
        # A chunk needs a unique ID. Combining file_path + name + index
        # keeps it unique even if two functions in different files share
        # a name (e.g. two __init__ methods).
        chunk_id = f"{chunk['file_path']}::{chunk['name']}::{i}"

        ids.append(chunk_id)
        embeddings.append(chunk["embedding"])
        documents.append(chunk["text"])
        metadatas.append({
            "file_path": chunk["file_path"],
            "name": chunk["name"],
            "type": chunk["type"],
            "start_line": chunk["start_line"],
            "end_line": chunk["end_line"],
        })

    # add() is the actual write. Chroma batches this internally, so
    # passing all chunks at once is fine (and much faster than calling
    # add() once per chunk in a loop, same batching idea as embedding).
    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas,
    )

    print(f"Stored {len(chunks)} chunks in collection 'repo_{repo_id}'")


if __name__ == "__main__":
    from clone import clone_repo, get_repo_id
    from chunker import chunk_repo
    from embedder import embed_chunks

    repo_url = "https://github.com/psf/requests"
    repo_path = clone_repo(repo_url)
    repo_id = get_repo_id(repo_url)

    chunks = chunk_repo(repo_path)
    chunks = embed_chunks(chunks)
    store_chunks(chunks, repo_id)

    # Sanity check: ask the collection how many items it holds.
    collection = get_collection(repo_id)
    print(f"\nCollection now contains {collection.count()} items")