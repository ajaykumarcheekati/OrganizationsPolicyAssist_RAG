
import json
import hashlib
from pathlib import Path

from structured_splitter import (
    split_paragraph,
    split_table,
    token_count
)

INPUT = Path("data/parsed/leave_policy_chunks.json")
OUTPUT = Path("data/parsed/leave_policy_structured_children.json")

MAX_TOKENS = 500


def make_id(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:20]


def build_children(parents):
    children = []

    for parent in parents:
        parent_id = parent["chunk_id"]

        for element in parent["elements"]:
            element_type = element["type"]

            if element_type == "table":
                pieces = split_table(
                    element["rows"],
                    MAX_TOKENS
                )
            elif element_type in ("text", "paragraph"):
                pieces = split_paragraph(
                    element["text"],
                    MAX_TOKENS
                )
            else:
                raise ValueError(
                    f"Unsupported element type: {element_type}"
                )

            for index, piece in enumerate(pieces):
                if not piece.strip():
                    continue

                section_path = " > ".join(
                    p for p in [
                        parent.get("parent_section"),
                        parent["section_title"]
                    ] if p
                )

                text = (
                    f"Document: {parent['document']}\n"
                    f"Section: {section_path}\n\n"
                    f"{piece}"
                )

                child_id = make_id(
                    f"{parent_id}:"
                    f"{element['element_index']}:"
                    f"{index}:{piece}"
                )

                children.append({
                    "child_id": child_id,
                    "parent_id": parent_id,
                    "document": parent["document"],
                    "section_number": parent["section_number"],
                    "element_type": element_type,
                    "text": text,
                    "page": element["page"],
                    "bbox": element.get("bbox"),
                    "token_count": token_count(text)
                })

    return children


def main():
    parents = json.loads(
        INPUT.read_text(encoding="utf-8")
    )

    children = build_children(parents)

    OUTPUT.write_text(
        json.dumps(children, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("Parents:", len(parents))
    print("Children:", len(children))

    for child in children:
        if child["section_number"] == "3.2":
            print("\nPTO child:")
            print(child["element_type"])
            print(child["text"])
            print("Page:", child["page"])
            print("Tokens:", child["token_count"])

    assert all(
        c["token_count"] <= MAX_TOKENS
        for c in children
    ), "Child exceeds token budget"

    print("\nToken budget validation passed.")


if __name__ == "__main__":
    main()
