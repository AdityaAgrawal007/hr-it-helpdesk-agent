"""Find the policy sections that are closest to a question."""

from app.rag.ingest import CHROMA_DIR, open_collection

TOP_K = 3

# Cosine distance: 0 means same direction, larger means less related.
# Sections further away than this are dropped. Chosen from measured scores (see README):
# it keeps out every unanswerable question tried, but also some reworded real ones.
MAX_DISTANCE = 0.60


def search(question, chroma_dir=CHROMA_DIR):
    """Return up to 3 {"source", "text"} dicts, closest first, or [] if nothing is close enough."""
    collection = open_collection(chroma_dir)
    if collection.count() == 0:
        # An empty index must not look like "the policies do not cover this".
        raise RuntimeError("The policy index is empty. Build it with: python -m app.rag.ingest")

    found = collection.query(query_texts=[question], n_results=TOP_K)
    return [
        {"source": source, "text": text}
        for source, text, distance in zip(found["ids"][0], found["documents"][0], found["distances"][0])
        if distance <= MAX_DISTANCE
    ]
