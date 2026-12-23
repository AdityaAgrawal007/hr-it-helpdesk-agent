"""Build the policy search index:  python -m app.rag.ingest

Each "##" section of each policy file becomes one chunk.
"""

import os
from pathlib import Path

import chromadb
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
POLICY_DIR = ROOT / "data" / "policies"
load_dotenv(ROOT / ".env")
CHROMA_DIR = ROOT / (os.getenv("CHROMA_DIR") or ".chroma")


def open_collection(chroma_dir):
    """The Chroma collection, compared by cosine distance.

    Chroma embeds text itself, with its local all-MiniLM-L6-v2 model.
    """
    client = chromadb.PersistentClient(
        path=str(chroma_dir), settings=chromadb.Settings(anonymized_telemetry=False)
    )
    return client.get_or_create_collection("policies", configuration={"hnsw": {"space": "cosine"}})


def split_sections(path):
    """Return (source, text) for every "##" section of one policy file.

    The title and heading start each text, so a short section keeps its context.
    Any text above the first "##" is kept with the first section.
    """
    head, *sections = path.read_text(encoding="utf-8").split("\n## ")
    title_line, _, intro = head.partition("\n")
    title = title_line.lstrip("# ").strip()

    chunks = []
    for number, section in enumerate(sections):
        heading, _, body = section.partition("\n")
        parts = [f"{title} - {heading.strip()}", intro.strip() if number == 0 else "", body.strip()]
        chunks.append((f"{path.name} > {heading.strip()}", "\n\n".join(p for p in parts if p)))
    return chunks


def ingest(policy_dir=POLICY_DIR, chroma_dir=CHROMA_DIR):
    """Store every section and return how many are stored.

    The source is also the id, so running this again overwrites instead of duplicating.
    """
    chunks = [chunk for path in sorted(Path(policy_dir).glob("*.md")) for chunk in split_sections(path)]
    sources = [source for source, _ in chunks]

    collection = open_collection(chroma_dir)
    collection.upsert(ids=sources, documents=[text for _, text in chunks])

    # Remove sections that were renamed or deleted since the last run.
    stale = [old for old in collection.get()["ids"] if old not in sources]
    if stale:
        collection.delete(ids=stale)
    return collection.count()


if __name__ == "__main__":
    print(f"Indexed {ingest()} sections into {CHROMA_DIR}")
