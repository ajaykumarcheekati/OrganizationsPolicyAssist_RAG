
import json
import hashlib
import re
from pathlib import Path

from structured_splitter import (
    split_paragraph,
    split_table,
    token_count
)

INPUT = Path("data/parsed/leave_policy_chunks_updated.json")
OUTPUT = Path("data/parsed/leave_policy_packed_children_updated.json")

MAX_TOKENS = 500


def make_id(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:20]


def section_prefix(parent):
    path = " > ".join(
        x for x in [
            parent.get("parent_section"),
            parent["section_title"]
        ] if x
    )
    return (
        f"Document: {parent['document']}\n"
        f"Section: {path}\n\n"
    )


def render_table(rows):
    # Reuse split_table's Markdown formatting.
    pieces = split_table(rows, max_tokens=MAX_TOKENS)

    return pieces


def make_child(parent, pieces, child_index):
    prefix = section_prefix(parent)
    text = prefix + "\n\n".join(
        p["content"] for p in pieces
    )

    pages = sorted({
        p["page"] for p in pieces
    })

    sources = [
        {
            "page": p["page"],
            "bbox": p.get("bbox"),
            "element_index": p["element_index"]
        }
        for p in pieces
    ]

    child_id = make_id(
        f"{parent['chunk_id']}:{child_index}:{text}"
    )

    return {
        "child_id": child_id,
        "parent_id": parent["chunk_id"],
        "document": parent["document"],
        "section_number": parent["section_number"],
        "text": text,
        "token_count": token_count(text),
        "pages": pages,
        "sources": sources
    }

def is_faq_piece(parent, piece):
    section_title = parent.get("section_title", "")

    is_faq_section = (
        "frequently asked questions" in section_title.lower()
        or "faq" in section_title.lower()
    )

    is_qa_pair = re.match(
        r"^\s*Q\d+\s*:",
        piece["content"],
        re.IGNORECASE
    ) is not None

    return is_faq_section and is_qa_pair

def build_children(parents):
    children = []

    for parent in parents:
        prefix = section_prefix(parent)
        content_budget = MAX_TOKENS - token_count(prefix)

        if content_budget <= 0:
            raise ValueError(
                "Section metadata exceeds token budget"
            )

        pieces = []

        for element in parent["elements"]:
            if element["type"] == "table":
                contents = split_table(
                    element["rows"], content_budget
                )
            elif element["type"] in ("text", "paragraph"):
                contents = split_paragraph(
                    element["text"], content_budget
                )
            else:
                raise ValueError(
                    f"Unsupported type: {element['type']}"
                )

            for content in contents:
                if not content.strip():
                    continue

                pieces.append({
                    "content": content,
                    "page": element["page"],
                    "bbox": element.get("bbox"),
                    "element_index": element["element_index"]
                })

        current = []
        child_index = 0

        def flush():
            nonlocal current, child_index

            if not current:
                return

            child = make_child(
                parent, current, child_index
            )

            assert child["token_count"] <= MAX_TOKENS

            children.append(child)
            child_index += 1
            current = []

        for piece in pieces:

            if is_faq_piece(parent, piece):
                # Finish any previously accumulated content.
                flush()

                # Store this FAQ pair independently.
                current.append(piece)
                flush()
                continue

            candidate = current + [piece]

            candidate_text = (
                prefix + "\n\n".join(
                    p["content"] for p in candidate
                )
            )

            if token_count(candidate_text) > MAX_TOKENS:
                flush()

            current.append(piece)

        flush()

    return children


def main():
    parents = json.loads(
        INPUT.read_text(encoding="utf-8")
    )

    children = build_children(parents)

    
    for parent in parents:
        expected = {
            e["element_index"]
            for e in parent["elements"]
            if e.get("text", "").strip() or e.get("rows")
        }

        actual = {
            source["element_index"]
            for child in children
            if child["parent_id"] == parent["chunk_id"]
            for source in child["sources"]
        }

        assert expected == actual, (
            f"Source coverage failed: {parent['section_number']}"
        )

    print("Source element coverage validation passed.")


    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(children, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("Parents:", len(parents))
    print("Packed children:", len(children))

    for child in children:
        if child["section_number"] == "3.2":
            print("\nPTO packed child:")
            print(child["text"])
            print("Pages:", child["pages"])
            print("Tokens:", child["token_count"])

    assert all(
        c["token_count"] <= MAX_TOKENS
        for c in children
    )

    print("\nToken budget validation passed.")
    print("Saved:", OUTPUT)


if __name__ == "__main__":
    main()
