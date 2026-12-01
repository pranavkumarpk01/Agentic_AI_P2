"""
view_data.py  -  see what is stored inside Qdrant.

Local-mode Qdrant is just files in the qdrant_data/ folder, so there is no web page.
This script reads every point and prints it.

    python view_data.py              # id, metadata and text of every chunk
    python view_data.py --vectors    # also show the first numbers of each vector

Note: close other scripts first (local mode allows one process at a time).
"""
import sys
from config import COLLECTION
from ingest.vector_store import get_client


def main():
    show_vectors = "--vectors" in sys.argv
    client = get_client()

    if not client.collection_exists(COLLECTION):
        raise SystemExit(f"Collection '{COLLECTION}' not found. Run: python -m ingest.ingest")

    total = client.count(COLLECTION).count
    print(f"Collection '{COLLECTION}' has {total} points\n")

    # scroll = read points page by page (no search, just list them)
    points, _ = client.scroll(
        collection_name=COLLECTION,
        limit=1000,
        with_payload=True,
        with_vectors=show_vectors,
    )
    for p in points:
        pl = p.payload
        print(f"id={p.id:<3} category={pl['category']:<9} section {pl['section_no']}: {pl['section']}")
        print(f"       text: {pl['text'][:110]}...")
        if show_vectors:
            print(f"       vector: {len(p.vector)} numbers, first 5 = {[round(x, 3) for x in p.vector[:5]]}")
        print()


if __name__ == "__main__":
    main()
