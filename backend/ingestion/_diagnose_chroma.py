"""
Diagnostic script — not part of the final project.
Prints after every single step so we can see exactly where the crash
happens, since normal exceptions aren't being raised (it's a native
crash, not a Python error).
"""

import sys

print("1. Importing chromadb...", flush=True)
import chromadb
print("   OK", flush=True)

print("2. Creating PersistentClient...", flush=True)
client = chromadb.PersistentClient(path="../chroma_db_debug")
print("   OK", flush=True)

print("2b. Creating IN-MEMORY client instead...", flush=True)
mem_client = chromadb.Client()
print("   OK", flush=True)

print("2c. Creating collection on IN-MEMORY client...", flush=True)
mem_collection = mem_client.get_or_create_collection(name="debug_mem", embedding_function=None)
print("   OK", flush=True)

print("2d. Adding ONE tiny fake item to IN-MEMORY collection...", flush=True)
mem_collection.add(
    ids=["test1"],
    embeddings=[[0.1, 0.2, 0.3]],
    documents=["hello world"],
    metadatas=[{"file": "test.py"}],
)
print("   OK -- in-memory add worked fine!", flush=True)

print("3. Creating collection (embedding_function=None)...", flush=True)
collection = client.get_or_create_collection(name="debug_test", embedding_function=None)
print("   OK", flush=True)

print("4. Adding ONE tiny fake item...", flush=True)
collection.add(
    ids=["test1"],
    embeddings=[[0.1, 0.2, 0.3]],
    documents=["hello world"],
    metadatas=[{"file": "test.py"}],
)
print("   OK", flush=True)

print("5. Counting...", flush=True)
count = collection.count()
print(f"   OK, count = {count}", flush=True)

print("\nALL STEPS PASSED", flush=True)