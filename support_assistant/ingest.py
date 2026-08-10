"""
ingest.py — Loads Zepto's 8-document policy corpus, chunks it, embeds each
chunk locally with sentence-transformers, and stores the embeddings in a
persistent ChromaDB collection.

Chunking: one chunk per document. Each of the 8 policy documents is a single
short paragraph (well under a few hundred words), so a simple per-document
chunk is sufficient and keeps each chunk's context coherent — splitting a
single self-contained policy paragraph into smaller pieces would only cut
sentences apart without any benefit here.

Embeddings: sentence-transformers/all-MiniLM-L6-v2, running entirely locally
— no API key, no account, no cost.

Run:
    python ingest.py
Output:
    A persistent ChromaDB collection on disk at ./chroma_db, named
    "zepto_policies", containing one embedded vector per document.
"""

from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

DOCS_DIR = Path("docs")
CHROMA_PATH = "./chroma_db"
COLLECTION_NAME = "zepto_policies"
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"


def load_documents():
    """Return [(doc_id, text)] for every doc_XX.txt file in docs/, one chunk per document."""
    documents = []
    for path in sorted(DOCS_DIR.glob("doc_*.txt")):
        text = path.read_text(encoding="utf-8").strip()
        doc_id = path.stem  # e.g. "doc_01"
        documents.append((doc_id, text))
    return documents


def build_index():
    documents = load_documents()
    print(f"Loaded {len(documents)} documents from {DOCS_DIR}/")

    model = SentenceTransformer(EMBED_MODEL_NAME)
    texts = [text for _, text in documents]
    embeddings = model.encode(texts, show_progress_bar=True, normalize_embeddings=True).tolist()

    client = chromadb.PersistentClient(path=CHROMA_PATH)
    # Recreate the collection each run so re-ingesting is idempotent
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},  # cosine similarity, matching normalized embeddings
    )

    collection.add(
        ids=[doc_id for doc_id, _ in documents],
        embeddings=embeddings,
        documents=texts,
        metadatas=[{"source": f"{doc_id}.txt"} for doc_id, _ in documents],
    )

    print(f"Stored {collection.count()} embedded chunks in ChromaDB collection '{COLLECTION_NAME}' at {CHROMA_PATH}")


if __name__ == "__main__":
    build_index()
