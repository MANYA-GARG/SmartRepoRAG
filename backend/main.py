"""
Step 6: FastAPI app -- the web layer that ties everything together.

This is what your React frontend will actually talk to. Notice this
file contains almost NO real logic itself -- it just receives a request,
calls the functions we already built and tested (clone_repo, chunk_repo,
embed_chunks, store_chunks, search_chunks, generate_answer), and returns
a response. This separation is intentional and worth explaining in an
interview: the web framework is a thin layer on top of logic that
already works and was already tested independently, not tangled
together with it.
"""

import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "ingestion"))
sys.path.append(os.path.join(os.path.dirname(__file__), "query"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from clone import clone_repo, get_repo_id
from chunker import chunk_repo, generate_summary_chunk
from embedder import embed_chunks
from store import store_chunks, get_collection, _client as chroma_client
from retriever import search_chunks
from generator import generate_answer

app = FastAPI(title="CodeQuery API")

# The browser blocks cross-origin requests by default (a security
# feature) -- our React app on port 5173 and our API on port 8000 count
# as different "origins" even though they're both on localhost. This
# middleware explicitly tells the browser "requests from the Vite dev
# server are allowed," which is what makes the OPTIONS preflight
# request succeed instead of getting rejected before our POST even runs.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request/response schemas -----------------------------------------
# Pydantic models define exactly what shape of JSON we expect in, and
# what shape we promise to send out. FastAPI uses these to auto-validate
# incoming requests (a malformed request gets rejected automatically,
# before our code even runs) and to auto-generate API docs.

class IngestRequest(BaseModel):
    repo_url: str


class IngestResponse(BaseModel):
    repo_id: str
    num_chunks: int
    status: str


class QueryRequest(BaseModel):
    repo_id: str
    question: str
    k: int = 5  # default value -- caller can override, but doesn't have to


class SourceInfo(BaseModel):
    file_path: str
    name: str
    start_line: int
    end_line: int
    similarity: float
    text: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]


# --- Endpoints -----------------------------------------------------------

@app.get("/")
def health_check():
    """Simple endpoint to confirm the server is running at all."""
    return {"status": "ok", "message": "CodeQuery API is running"}


@app.post("/ingest", response_model=IngestResponse)
def ingest(request: IngestRequest):
    """
    Clone a repo, chunk it, embed the chunks, and store them.
    This is synchronous (the request waits until the whole pipeline
    finishes) -- fine for small repos and for a learning project. Your
    interview report already covers the correct production answer:
    this should become an async background job for large repos, so the
    caller isn't stuck waiting minutes for a response.
    """
    try:
        repo_path = clone_repo(request.repo_url)
        repo_id = get_repo_id(request.repo_url)

        chunks = chunk_repo(repo_path)
        if not chunks:
            raise HTTPException(status_code=400, detail="No supported source files found in this repo")

        # Add the one special repo-level summary chunk alongside all the
        # normal function/class/block chunks -- this is what lets broad
        # "explain the whole repo" questions get routed to something
        # meaningful instead of failing to match any single function.
        chunks.append(generate_summary_chunk(repo_path))

        chunks = embed_chunks(chunks)
        store_chunks(chunks, repo_id)

        return IngestResponse(
            repo_id=repo_id,
            num_chunks=len(chunks),
            status="success",
        )
    except HTTPException:
        raise
    except Exception as e:
        # Catching broadly here and returning a clean 500 error instead
        # of letting a raw Python traceback leak back to the caller.
        # In a bigger project we'd log the real exception somewhere too.
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    """
    Answer a question about a previously ingested repo.
    """
    collection = get_collection(request.repo_id)
    if collection.count() == 0:
        raise HTTPException(
            status_code=404,
            detail="This repo hasn't been ingested yet. Call /ingest first.",
        )

    try:
        chunks = search_chunks(request.question, request.repo_id, k=request.k)
        result = generate_answer(request.question, chunks, repo_id=request.repo_id)

        return QueryResponse(
            answer=result["answer"],
            sources=[SourceInfo(**s) for s in result["sources"]],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get("/repos")
def list_repos():
    """
    List every repo that's been ingested so far, by listing Chroma's
    collections directly (each collection = one repo, remember).
    """
    collections = chroma_client.list_collections()
    return {
        "repos": [
            {"repo_id": c.name.replace("repo_", ""), "num_chunks": c.count()}
            for c in collections
        ]
    }