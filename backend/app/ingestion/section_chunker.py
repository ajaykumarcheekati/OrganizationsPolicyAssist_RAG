import json
import re
import hashlib
from pathlib import Path

INPUT = Path("data/parsed/leave_policy_structured_unified.json")
OUTPUT = Path("data/parsed/leave_policy_chunks_updated.json")

# Numbered headings such as 3.0, 3.2, 3.2.1
HEADING_PATTERN = re.compile(
    r"^(\d+(?:\.\d+)+)\s+(.+)$"
)


def detect_heading(element):
    if element["type"] != "text":
        return None

    text = element["text"].strip()

    # Reject multi-paragraph blocks and very long text.
    if "\n" in text or len(text) > 160:
        return None

    match = HEADING_PATTERN.match(text)
    if not match:
        return None

    # Font evidence helps avoid treating numbered
    # body paragraphs as headings.
    fonts = element.get("fonts", [])
    if fonts and not any("Bold" in f for f in fonts):
        return None

    return {
        "number": match.group(1),
        "title": match.group(2)
    }


def table_to_markdown(rows):
    if not rows:
        return ""

    clean_rows = [
        [str(cell or "").replace("\n", " ").strip()
         for cell in row]
        for row in rows
    ]

    headers = clean_rows[0]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |"
    ]

    for row in clean_rows[1:]:
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)

def find_toc_start(elements):
    """
    Locate the first table of contents entry.

    Baseline for this specific Leave Policy document.
    """
    candidates = []

    for index, element in enumerate(elements):
        if element.get("type") not in ("text", "paragraph"):
            continue

        text = element.get("text", "").strip()

        if text.startswith("Table of Contents"):
            candidates.append(index)

    if len(candidates) != 1:
        raise ValueError(
            "Could not uniquely identify the table of contents. "
            f"Candidates found: {len(candidates)}"
        )

    return candidates[0]

def find_body_start(elements):
    """
    Locate the first actual policy section.

    Baseline for this specific Leave Policy document.
    """
    candidates = []

    for index, element in enumerate(elements):
        if element.get("type") not in ("text", "paragraph"):
            continue

        text = element.get("text", "").strip()

        if text == "1.1 Purpose and Scope":
            candidates.append(index)

    if len(candidates) != 1:
        raise ValueError(
            "Could not uniquely identify the policy body. "
            f"Candidates found: {len(candidates)}"
        )

    return candidates[0]

def normalize_text(text):
    return text.replace("Entti lement", "Entitlement")

def build_sections(document):
    sections = []
    current = None
    parent_heading = None

    elements = document["elements"]
    table_of_content_start = find_toc_start(elements)
    body_start = find_body_start(elements)

    print("Policy body starts at element:", body_start)


# skip processing the data just from table_of_content_start to body_start, as those are the table of contents entries   
    
    for index in range(0, len(elements)):
        element = elements[index]
        page = element["page"]

       
        if index < body_start  and index >= table_of_content_start:
            continue

        heading = detect_heading(element)

        if heading:
            number = heading["number"]

            # 3.0 is a parent section; 3.2 is a child.
            if number.endswith(".0"):
                parent_heading = heading["title"]

            current = {
                "section_number": number,
                "section_title": heading["title"],
                "parent_section": parent_heading,
                "elements": []
            }

            sections.append(current)
            continue

        if current is None:
            current = {
                "section_number": "unclassified",
                "section_title": "Unclassified",
                "parent_section": None,
                "elements": []
            }
            sections.append(current)

        current["elements"].append({
            **element,
            "element_index": index
        })

    return sections


def create_chunks(document, sections):
    chunks = []

    for section in sections:
        if not section["elements"]:
            continue

        parts = []
        pages = set()
        element_indices = []
        bboxes = []

        for element in section["elements"]:
            pages.add(element["page"])
            element_indices.append(element["element_index"])

            if element.get("bbox"):
                bboxes.append({
                    "page": element["page"],
                    "bbox": element["bbox"]
                })

            if element["type"] == "table":
                content = table_to_markdown(element["rows"])
            elif element["type"] in ("text", "paragraph"):
                content = element["text"].strip()
            else:
                # Unsupported element types need a separate
                # handling strategy later.
                continue

            if content:
                parts.append(content)

        if not parts:
            continue

        section_path = " > ".join(
            p for p in [
                section["parent_section"],
                section["section_title"]
            ] if p and p != section["section_title"]
        )

        if section_path:
            section_path += " > " + section["section_title"]
        else:
            section_path = section["section_title"]

        content = "\n\n".join(parts)

        chunk_text = (
            f"Document: {document['document']}\n"
            f"Section: {section_path}\n\n"
            f"{content}"
        )

        chunk_text = normalize_text(chunk_text)

        stable_key = (
            f"{document.get('document_id', document['document'])}:"
            f"{section['section_number']}:{content}"
        )
        chunk_id = hashlib.sha256(
            stable_key.encode("utf-8")
        ).hexdigest()[:20]

        chunks.append({
            "chunk_id": chunk_id,
            "document": document["document"],
            "section_number": section["section_number"],
            "section_title": section["section_title"],
            "parent_section": section["parent_section"],
            "text": chunk_text,
            "pages": sorted(pages),
            "element_indices": element_indices,
            "source_bboxes": bboxes,
            "elements": section["elements"]
        })

    return chunks


def main():
    document = json.loads(INPUT.read_text(encoding="utf-8"))

    sections = build_sections(document)
    chunks = create_chunks(document, sections)

    OUTPUT.write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("Sections detected:", len(sections))
    print("Chunks generated:", len(chunks))

    for chunk in chunks:
        print(
            chunk["section_number"],
            chunk["section_title"],
            "Pages:", chunk["pages"],
            "Characters:", len(chunk["text"])
        )

    pto = [
        c for c in chunks
        if c["section_number"] == "3.2"
    ]

    assert len(pto) == 1, "Expected one PTO entitlement section"
    assert "0 - 2 years" in pto[0]["text"]
    assert "5+ years" in pto[0]["text"]
    assert "part-time employees" in pto[0]["text"]
    assert "3.3 Accrual Schedule" not in pto[0]["text"]

    print("\nPTO section validation passed.")
    print("Saved:", OUTPUT)


if __name__ == "__main__":
    main()
