import json
import hashlib
from pathlib import Path

import pymupdf


def extract_pdf(pdf_path: str) -> dict:
    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    pdf_bytes = path.read_bytes()
    document_hash = hashlib.sha256(pdf_bytes).hexdigest()

    result = {
        "document_name": path.name,
        "document_id": document_hash,
        "page_count": 0,
        "pages": [],
    }

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDFs are not supported")

        result["page_count"] = len(doc)

        for page_index, page in enumerate(doc):
            page_data = {
                "page_number": page_index + 1,
                "width": page.rect.width,
                "height": page.rect.height,
                "blocks": [],
            }

            raw = page.get_text("dict", sort=True)

            for block in raw["blocks"]:
                if block["type"] != 0:
                    continue

                lines = []
                font_sizes = []
                fonts = []

                for line in block["lines"]:
                    spans = line["spans"]

                    line_text = "".join(
                        span["text"] for span in spans
                    ).strip()

                    if line_text:
                        lines.append(line_text)

                    for span in spans:
                        if span["text"].strip():
                            font_sizes.append(span["size"])
                            fonts.append(span["font"])

                text = "\n".join(lines).strip()

                if not text:
                    continue

                page_data["blocks"].append({
                    "text": text,
                    "bbox": list(block["bbox"]),
                    "max_font_size": (
                        max(font_sizes) if font_sizes else None
                    ),
                    "fonts": sorted(set(fonts)),
                })

            result["pages"].append(page_data)

    return result

import pymupdf
import json


def extract_tables(pdf_path):
    extracted_tables = []

    with pymupdf.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):

            tables = page.find_tables()

            for table_index, table in enumerate(tables.tables):

                table_data = {
                    "page_number": page_number,
                    "table_index": table_index,
                    "bbox": list(table.bbox),
                    "row_count": table.row_count,
                    "column_count": table.col_count,
                    "rows": table.extract()
                }

                extracted_tables.append(table_data)

    return extracted_tables

import pymupdf


def compare_table_strategies(pdf_path):
    strategies = ["lines", "lines_strict", "text"]

    with pymupdf.open(pdf_path) as doc:
        for strategy in strategies:
            print(f"\nSTRATEGY: {strategy}")
            total_tables = 0

            for page_number, page in enumerate(doc, start=1):
                finder = page.find_tables(strategy=strategy)

                for table in finder.tables:
                    total_tables += 1

                    print(
                        f"Page: {page_number}, "
                        f"Rows: {table.row_count}, "
                        f"Columns: {table.col_count}"
                    )

                    for row in table.extract():
                        print(row)

            print(f"Total tables: {total_tables}")


if __name__ == "__main__":
    # source = "data/sample_policies/Leave Policy.pdf"
    # output = Path("data/parsed/leave_policy.json")

    # output.parent.mkdir(parents=True, exist_ok=True)

    # parsed = extract_pdf(source)

    # output.write_text(
    #     json.dumps(parsed, indent=2, ensure_ascii=False),
    #     encoding="utf-8",
    # )

    # print("Document:", parsed["document_name"])
    # print("Pages:", parsed["page_count"])
    # print("Blocks:", sum(
    #     len(page["blocks"]) for page in parsed["pages"]
    # ))
    # print("Saved:", output)

    # pdf_path = "data/sample_policies/Leave Policy.pdf"

    # tables = extract_tables(pdf_path)

    # print("Total tables detected:", len(tables))
    # # print the first table for verification
    # if tables:
    #     print("First table details:")
    #     print(json.dumps(tables[0], indent=2, ensure_ascii=False))  

    compare_table_strategies(
    "data/sample_policies/Leave Policy.pdf"
)