
import json
from pathlib import Path
import chromadb

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHROMA_PATH = PROJECT_ROOT / "data" / "chroma_db"
    
CHILDREN_PATH = Path(
    PROJECT_ROOT / "data/parsed/leave_policy_packed_children_updated.json"
)
PARENTS_PATH = Path(
    PROJECT_ROOT / "data/parsed/leave_policy_chunks_updated.json"
)
DB_PATH = str(CHROMA_PATH)
COLLECTION = "leave_policy_v3"


def main():
    children = json.loads(
        CHILDREN_PATH.read_text(encoding="utf-8")
    )
    parents = json.loads(
        PARENTS_PATH.read_text(encoding="utf-8")
    )

    parent_ids = {p["chunk_id"] for p in parents}

    assert all(
        c["parent_id"] in parent_ids
        for c in children
    ), "Orphan child detected"

    client = chromadb.PersistentClient(path=DB_PATH)

    # Recreate only our development collection.
    try:
        client.delete_collection(COLLECTION)
    except chromadb.errors.NotFoundError:
        pass

    collection = client.get_or_create_collection(
        name=COLLECTION
    )

    collection.add(
        ids=[c["child_id"] for c in children],
        documents=[c["text"] for c in children],
        metadatas=[
            {
                "parent_id": c["parent_id"],
                "document": c["document"],
                "section_number": c["section_number"],
                "pages": ",".join(map(str, c["pages"]))
            }
            for c in children
        ]
    )

    print("Parents available:", len(parents))
    print("Indexed children:", collection.count())
    print("Collection:", COLLECTION)
    print("Database:", DB_PATH)


if __name__ == "__main__":
    main()
