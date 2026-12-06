
from pathlib import Path
import json
import pymupdf


def overlap_ratio(box_a, box_b):
    """Fraction of text block area covered by a table."""
    a = pymupdf.Rect(box_a)
    b = pymupdf.Rect(box_b)

    intersection = a & b

    if intersection.is_empty or a.get_area() == 0:
        return 0.0

    return intersection.get_area() / a.get_area()


def extract_structured_document(pdf_path):
    elements = []

    with pymupdf.open(pdf_path) as doc:
        for page_index, page in enumerate(doc):
            page_number = page_index + 1

            tables = page.find_tables(strategy="lines")
            table_boxes = []

            # Extract structured tables
            for table_index, table in enumerate(tables.tables):
                table_boxes.append(table.bbox)

                elements.append({
                    "type": "table",
                    "page": page_number,
                    "bbox": list(table.bbox),
                    "table_index": table_index,
                    "rows": table.extract(),
                })

            # Extract non-table text
            raw = page.get_text("dict", sort=True)

            for block in raw["blocks"]:
                if block["type"] != 0:
                    continue

                lines = []

                for line in block["lines"]:
                    line_text = "".join(
                        span["text"]
                        for span in line["spans"]
                    ).strip()

                    if line_text:
                        lines.append(line_text)

                text = "\n".join(lines).strip()

                if not text:
                    continue

                # Exclude text mostly inside a table
                if any(
                    overlap_ratio(block["bbox"], table_box) > 0.5
                    for table_box in table_boxes
                ):
                    continue

                elements.append({
                    "type": "text",
                    "page": page_number,
                    "bbox": list(block["bbox"]),
                    "text": text,
                })

    # Sort by page and vertical position
    elements.sort(
        key=lambda item: (
            item["page"],
            item["bbox"][1],
            item["bbox"][0],
        )
    )

    return {
        "document": Path(pdf_path).name,
        "elements": elements,
    }


if __name__ == "__main__":
    result = extract_structured_document(
        "data/sample_policies/Leave Policy_updated.pdf"
    )

    output = Path("data/parsed/leave_policy_structured_unified.json")
    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Total elements:", len(result["elements"]))

    print(
        "Tables:",
        sum(
            element["type"] == "table"
            for element in result["elements"]
        )
    )
