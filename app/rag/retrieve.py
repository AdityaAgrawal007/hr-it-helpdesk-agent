"""Find the policy sections that are closest to a question."""

from app.rag.ingest import CHROMA_DIR, open_collection

TOP_K = 3

# Cosine distance: 0 means same direction, larger means less related.
# Sections further away than this are dropped. It only removes clearly unrelated questions
# (chosen from measured scores, see README). A section that gets through may still not
# answer the question: the agent's model has to decide that.
MAX_DISTANCE = 0.80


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
