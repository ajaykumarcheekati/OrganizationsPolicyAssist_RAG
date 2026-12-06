
import json
from pathlib import Path
import chromadb

# Resolve the project root from this file's location.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHROMA_PATH = PROJECT_ROOT / "data" / "chroma_db"
DB_PATH = str(CHROMA_PATH)
COLLECTION = "leave_policy_v3"
PARENTS_PATH = Path(
    PROJECT_ROOT /"data/parsed/leave_policy_chunks_updated.json"
)


def retrieve(question, top_k=3):
    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_collection(COLLECTION)

    parents = json.loads(
        PARENTS_PATH.read_text(encoding="utf-8")
    )
    parent_lookup = {
        p["chunk_id"]: p for p in parents
    }

    results = collection.query(
        query_texts=[question],
        n_results=min(top_k, collection.count())
    )

    retrieved = []
    seen_parents = set()

    for child_id, metadata, distance in zip(
        results["ids"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        parent_id = metadata["parent_id"]

        if parent_id in seen_parents:
            continue

        seen_parents.add(parent_id)

        parent = parent_lookup[parent_id]

        retrieved.append({
            "child_id": child_id,
            "parent_id": parent_id,
            "section": parent["section_title"],
            "pages": parent["pages"],
            "distance": distance,
            "text": parent["text"]
        })

    return retrieved


if __name__ == "__main__":
    question = (
    "What if I become sick during my vacation?"
    )

    results = retrieve(question)

    print("\nQUESTION:", question)

    for index, result in enumerate(results, start=1):
        print(f"\nRESULT {index}")
        print("Section:", result["section"])
        print("Pages:", result["pages"])
        print("Distance:", round(result["distance"], 4))
        print("Text:\n", result["text"][:1000])
