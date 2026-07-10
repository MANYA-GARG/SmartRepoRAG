"""
Step 2: Walk a cloned repo and split each Python file into function/class
level chunks using the `ast` module.

Why ast instead of just splitting text every N characters?
A fixed-size split has no idea where a function starts or ends — it can
cut a function in half. `ast` actually parses Python's grammar, so it
knows exactly where each function/class begins and ends, letting us cut
along real boundaries instead of arbitrary ones.
"""

import ast
import os

# Folders we never want to walk into. Their code isn't useful to search,
# and including it would waste embedding calls and pollute retrieval
# with noise (e.g. test fixtures, dependency code we didn't write).
SKIP_DIRS = {".git", "venv", "env", "__pycache__", "node_modules", ".tox", "build", "dist"}


def find_python_files(repo_path: str) -> list[str]:
    """
    Walk the repo directory tree and return paths to every .py file,
    skipping folders in SKIP_DIRS.
    """
    py_files = []
    for root, dirs, files in os.walk(repo_path):
        # Modifying `dirs` in place like this tells os.walk to not descend
        # into these folders at all — it's more efficient than walking in
        # and then filtering afterward.
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

        for f in files:
            if f.endswith(".py"):
                py_files.append(os.path.join(root, f))

    return py_files


def chunk_file(file_path: str, repo_path: str) -> list[dict]:
    """
    Parse a single Python file and extract one chunk per top-level
    function and class definition.

    Returns a list of chunk dicts, each with the actual code text plus
    metadata (file path, name, line numbers) — exactly the structure
    described in the architecture report.
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        source = f.read()

    try:
        tree = ast.parse(source)
    except SyntaxError:
        # Some files might be Python 2, or generated, or just broken.
        # We skip them rather than crashing the whole ingestion pipeline —
        # one bad file shouldn't take down the entire process.
        print(f"  Skipping (syntax error): {file_path}")
        return []

    source_lines = source.splitlines()
    chunks = []

    # ast.walk gives us every node in the file, but we only care about
    # function and class definitions — those are our "meaningful units".
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start_line = node.lineno          # 1-indexed line where it starts
            end_line = node.end_lineno         # 1-indexed line where it ends

            # Slice out just those lines from the original source.
            # source_lines is 0-indexed, node.lineno is 1-indexed, hence -1.
            chunk_text = "\n".join(source_lines[start_line - 1:end_line])

            chunk_type = "class" if isinstance(node, ast.ClassDef) else "function"

            chunks.append({
                "text": chunk_text,
                "name": node.name,
                "type": chunk_type,
                "file_path": os.path.relpath(file_path, repo_path),  # relative path, cleaner to display
                "start_line": start_line,
                "end_line": end_line,
            })

    return chunks


def chunk_repo(repo_path: str) -> list[dict]:
    """
    Run chunking across every Python file in the repo.
    This is the function ingestion.py (our orchestrator, built later)
    will actually call.
    """
    py_files = find_python_files(repo_path)
    print(f"Found {len(py_files)} Python files")

    all_chunks = []
    for file_path in py_files:
        file_chunks = chunk_file(file_path, repo_path)
        all_chunks.extend(file_chunks)

    print(f"Extracted {len(all_chunks)} chunks (functions + classes)")
    return all_chunks


if __name__ == "__main__":
    # Reuse the repo we cloned in step 1.
    from clone import clone_repo

    repo_path = clone_repo("https://github.com/psf/requests")
    chunks = chunk_repo(repo_path)

    print("\n--- Sample chunk ---")
    sample = chunks[0]
    print(f"Name: {sample['name']} ({sample['type']})")
    print(f"File: {sample['file_path']} lines {sample['start_line']}-{sample['end_line']}")
    print("Code:")
    print(sample["text"][:300])