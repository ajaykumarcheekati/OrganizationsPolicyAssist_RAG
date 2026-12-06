import json
import hashlib
from pathlib import Path

INPUT = Path("data/parsed/leave_policy_chunks_updated.json")
OUTPUT = Path("data/parsed/leave_policy_parent_child.json")

MAX_CHILD_CHARS = 600


def make_id(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:20]


def split_long_text(text, limit):
    """
    Split at word boundaries, not in the middle
    of a word. No content should be discarded.
    """
    words = text.split()
    pieces = []
    current = []

    for word in words:
        candidate = " ".join(current + [word])

        if len(candidate) > limit and current:
            pieces.append(" ".join(current))
            current = [word]
        else:
            current.append(word)

    if current:
        pieces.append(" ".join(current))

    return pieces


def build_parent_child(chunks):
    parents = []
    children = []

    for chunk in chunks:
        parent_id = chunk["chunk_id"]

        parents.append({
            "parent_id": parent_id,
            "document": chunk["document"],
            "section_number": chunk["section_number"],
            "section_title": chunk["section_title"],
            "text": chunk["text"],
            "pages": chunk["pages"],
            "source_bboxes": chunk["source_bboxes"]
        })

        # This is a temporary text-based splitter.
        # We will replace it with element-aware splitting.
        pieces = split_long_text(
            chunk["text"],
            MAX_CHILD_CHARS
        )

        for index, piece in enumerate(pieces):
            child_id = make_id(
                f"{parent_id}:{index}:{piece}"
            )

            children.append({
                "child_id": child_id,
                "parent_id": parent_id,
                "child_index": index,
                "document": chunk["document"],
                "section_number": chunk["section_number"],
                "text": piece,
                "pages": chunk["pages"]
            })

    return parents, children


def main():
    chunks = json.loads(
        INPUT.read_text(encoding="utf-8")
    )

    parents, children = build_parent_child(chunks)

    result = {
        "parents": parents,
        "children": children
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("Parent chunks:", len(parents))
    print("Child chunks:", len(children))

    for parent in parents:
        matching = [
            c for c in children
            if c["parent_id"] == parent["parent_id"]
        ]

        print(
            parent["section_number"],
            "->",
            len(matching),
            "children"
        )

    print("Saved:", OUTPUT)


if __name__ == "__main__":
    main()
