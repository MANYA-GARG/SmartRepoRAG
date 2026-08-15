"""
Step 2: Walk a cloned repo and split source files into chunks.

Python files get precise AST-based chunking (one chunk per function/
class, using Python's own `ast` module -- see chunk_python_file below).

Every other supported language falls back to a simpler, language-agnostic
strategy: fixed-size blocks of lines, with a little overlap between
blocks so we don't cut a function completely in half at a block boundary.

Why not full multi-language AST parsing (e.g. tree-sitter) for every
language? It needs compiled native grammars per language -- exactly the
kind of native binary dependency that caused real crashes on this
machine earlier (torch, chromadb). The block-based fallback below has
zero extra native dependencies, degrades gracefully, and is the honest,
defensible answer already in your interview report: "fall back to a
language-agnostic chunking strategy... so the fallback is graceful
instead of failing entirely."
"""

import ast
import os

SKIP_DIRS = {".git", "venv", "env", "__pycache__", "node_modules", ".tox", "build", "dist", ".next", "target"}

# File extensions we'll index at all. Anything not in this set (images,
# lockfiles, binaries, etc.) gets skipped entirely -- indexing them would
# waste embedding calls on content that isn't really "code" to ask about.
CODE_EXTENSIONS = {
    ".py",
    ".js", ".jsx", ".ts", ".tsx",
    ".java", ".c", ".cpp", ".h", ".hpp",
    ".go", ".rs", ".rb", ".php",
    ".cs", ".swift", ".kt",
}

# Block-fallback tuning: how many lines per chunk, and how much overlap
# between consecutive blocks. Overlap means if a function happens to
# start near the end of one block, the next block still captures the
# tail of it -- reduces (doesn't eliminate) the "cut a function in half"
# problem this whole chunking strategy is inherently more prone to than
# AST-based chunking.
BLOCK_SIZE_LINES = 40
BLOCK_OVERLAP_LINES = 5


def find_source_files(repo_path: str) -> list[str]:
    """
    Walk the repo and return paths to every file with a supported
    code extension, skipping folders in SKIP_DIRS.
    """
    source_files = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

        for f in files:
            ext = os.path.splitext(f)[1]
            if ext in CODE_EXTENSIONS:
                source_files.append(os.path.join(root, f))

    return source_files


def chunk_python_file(file_path: str, repo_path: str) -> list[dict]:
    """
    Precise chunking for Python files using the ast module -- one chunk
    per top-level function/class, exactly as before.
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        source = f.read()

    try:
        tree = ast.parse(source)
    except SyntaxError:
        print(f"  Skipping (syntax error): {file_path}")
        return []

    source_lines = source.splitlines()
    chunks = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start_line = node.lineno
            end_line = node.end_lineno
            chunk_text = "\n".join(source_lines[start_line - 1:end_line])
            chunk_type = "class" if isinstance(node, ast.ClassDef) else "function"

            chunks.append({
                "text": chunk_text,
                "name": node.name,
                "type": chunk_type,
                "file_path": os.path.relpath(file_path, repo_path),
                "start_line": start_line,
                "end_line": end_line,
            })

    return chunks


def chunk_generic_file(file_path: str, repo_path: str) -> list[dict]:
    """
    Language-agnostic fallback for any non-Python source file: split
    into fixed-size overlapping blocks of lines. Less precise than AST
    chunking (a block can still cut a function in half), but it works
    for ANY text-based language with zero extra dependencies, which is
    the honest trade-off we're making here.
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    if not lines:
        return []

    rel_path = os.path.relpath(file_path, repo_path)
    chunks = []

    start = 0
    while start < len(lines):
        end = min(start + BLOCK_SIZE_LINES, len(lines))
        block_text = "".join(lines[start:end])

        chunks.append({
            "text": block_text,
            # 1-indexed line numbers, matching how chunk_python_file
            # reports them, so downstream code (citations, etc.) doesn't
            # need to know or care which chunking strategy produced a
            # given chunk.
            "name": f"lines_{start + 1}-{end}",
            "type": "block",
            "file_path": rel_path,
            "start_line": start + 1,
            "end_line": end,
        })

        # Advance by (block size - overlap), not by the full block size,
        # so consecutive blocks share a few lines of context at the seam.
        start += BLOCK_SIZE_LINES - BLOCK_OVERLAP_LINES

    return chunks


def chunk_file(file_path: str, repo_path: str) -> list[dict]:
    """
    Dispatch to the right chunking strategy based on file extension.
    This is the one function callers actually use -- they don't need to
    know or care whether a file ended up using AST or block chunking.
    """
    ext = os.path.splitext(file_path)[1]
    if ext == ".py":
        return chunk_python_file(file_path, repo_path)
    else:
        return chunk_generic_file(file_path, repo_path)


def chunk_repo(repo_path: str) -> list[dict]:
    """
    Run chunking across every supported source file in the repo.
    """
    source_files = find_source_files(repo_path)
    print(f"Found {len(source_files)} source files")

    all_chunks = []
    for file_path in source_files:
        file_chunks = chunk_file(file_path, repo_path)
        all_chunks.extend(file_chunks)

    print(f"Extracted {len(all_chunks)} chunks")
    return all_chunks


def generate_summary_chunk(repo_path: str) -> dict:
    """
    Build one special chunk representing the REPO AS A WHOLE, not any
    single function. This is what lets us answer broad questions like
    "explain the architecture" or "what does this repo do overall" --
    no individual function chunk can ever represent that, no matter how
    we tune retrieval, because the information genuinely doesn't live
    in any one function. This chunk gives it somewhere to live.

    Built from two things:
      1. The README, if one exists (usually the best human-written
         summary of what a project does)
      2. A directory tree of source files, so the LLM can see the
         project's overall shape/organization
    """
    readme_text = ""
    for readme_name in ("README.md", "README.rst", "README.txt", "readme.md"):
        readme_path = os.path.join(repo_path, readme_name)
        if os.path.exists(readme_path):
            with open(readme_path, "r", encoding="utf-8", errors="ignore") as f:
                # Truncate -- READMEs can be huge, and we only need enough
                # to convey purpose/setup, not the entire document.
                readme_text = f.read()[:3000]
            break

    # Build a simple indented directory tree of source files only (skip
    # the noise folders, same SKIP_DIRS used everywhere else) so the
    # summary reflects the project's real structure.
    tree_lines = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        source_files_here = [f for f in files if os.path.splitext(f)[1] in CODE_EXTENSIONS]
        if not source_files_here:
            continue
        rel_root = os.path.relpath(root, repo_path)
        depth = 0 if rel_root == "." else rel_root.count(os.sep) + 1
        indent = "  " * depth
        if rel_root != ".":
            tree_lines.append(f"{indent}{os.path.basename(root)}/")
        for f in sorted(source_files_here):
            tree_lines.append(f"{indent}  {f}")

    tree_text = "\n".join(tree_lines[:150])  # cap length -- huge repos would blow up the prompt

    summary_text = f"README:\n{readme_text}\n\nPROJECT FILE STRUCTURE:\n{tree_text}"

    return {
        "text": summary_text,
        "name": "repo_overview",
        "type": "summary",
        "file_path": "__REPO_SUMMARY__",
        "start_line": 0,
        "end_line": 0,
    }


if __name__ == "__main__":
    from clone import clone_repo

    repo_path = clone_repo("https://github.com/psf/requests")
    chunks = chunk_repo(repo_path)

    print("\n--- Sample chunk ---")
    sample = chunks[0]
    print(f"Name: {sample['name']} ({sample['type']})")
    print(f"File: {sample['file_path']} lines {sample['start_line']}-{sample['end_line']}")
    print("Code:")
    print(sample["text"][:300])