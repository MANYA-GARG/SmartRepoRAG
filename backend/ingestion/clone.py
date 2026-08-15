"""
Step 1: Clone a GitHub repo to local disk.

This is the very first thing that has to happen before we can do anything
else — we can't chunk or embed code we don't have on disk yet.
"""

import subprocess
import os
import hashlib
import re


def normalize_repo_url(repo_url: str) -> str:
    """
    People often copy a GitHub URL straight from their browser, which
    can point at a specific folder or branch view, not the repo root --
    e.g. ".../tree/main/some_subfolder/". git clone needs the actual
    repository URL, not a page pointing INTO it. Rather than let that
    fail with a confusing raw git error, we detect and fix this common
    case automatically.
    """
    repo_url = repo_url.strip().rstrip("/")

    # Matches "github.com/{owner}/{repo}" at the start, then throws away
    # anything after it (like "/tree/main/subfolder").
    match = re.match(r"(https://github\.com/[^/]+/[^/]+)", repo_url)
    if match:
        return match.group(1)

    return repo_url


def get_repo_id(repo_url: str) -> str:
    """
    Turn a GitHub URL into a short, unique, filesystem-safe ID.

    Why we need this: if we just used the repo name as a folder name,
    two different repos both named "backend" would collide. Hashing the
    full URL guarantees uniqueness, and it's short enough to use as a
    folder name and later as a Chroma collection name.
    """
    return hashlib.sha256(repo_url.encode()).hexdigest()[:12]


def clone_repo(repo_url: str, base_dir: str = None) -> str:
    """
    Clone a GitHub repo into a unique local folder.

    Args:
        repo_url: e.g. "https://github.com/psf/requests"
        base_dir: where all cloned repos live on disk

    Returns:
        The local filesystem path where the repo now lives.
    """
    repo_url = normalize_repo_url(repo_url)
    repo_id = get_repo_id(repo_url)

    # Same reasoning as store.py: build the default path from THIS FILE's
    # location, not from wherever the terminal happens to be standing.
    # A plain "../repos" default would resolve differently depending on
    # whether you run clone.py directly (from ingestion/) versus having
    # main.py import and call it (running from backend/) -- and land in
    # a different, wrong folder in the second case.
    if base_dir is None:
        this_dir = os.path.dirname(os.path.abspath(__file__))
        base_dir = os.path.join(this_dir, "..", "repos")

    local_path = os.path.join(base_dir, repo_id)

    # If we already cloned this exact repo before, don't do it again.
    # This is the "avoid duplicate ingestion" idea from the API design report —
    # we're implementing the simple version of it right now.
    if os.path.exists(local_path):
        print(f"Repo already cloned at {local_path}, skipping clone.")
        return local_path

    os.makedirs(base_dir, exist_ok=True)

    print(f"Cloning {repo_url} ...")

    # --depth 1 means "shallow clone" — only get the latest snapshot of the
    # code, not the entire commit history. We don't need history for Q&A
    # over the current codebase, and this is much faster + smaller.
    result = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, local_path],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        # subprocess doesn't raise a Python exception on failure by default —
        # we have to check returncode ourselves and raise if it's non-zero.
        raise RuntimeError(f"git clone failed: {result.stderr}")

    print(f"Cloned successfully to {local_path}")
    return local_path


if __name__ == "__main__":
    # Quick manual test — run this file directly with `python clone.py`
    # to check this piece works before we build anything on top of it.
    test_url = "https://github.com/psf/requests"
    path = clone_repo(test_url)
    print("Repo ID:", get_repo_id(test_url))
    print("Files at top level:", os.listdir(path)[:10])