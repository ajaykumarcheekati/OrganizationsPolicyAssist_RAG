from pathlib import Path
import sys

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1])
)

from backend.app.ingestion.pdf_parser_v1 import extract_pdf


PDF_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "sample_policies"
    / "Leave Policy.pdf"
)


def test_pdf_extraction():
    result = extract_pdf(str(PDF_PATH))

    assert result["page_count"] > 0
    assert len(result["document_id"]) == 64

    assert all(
        page["page_number"] == index + 1
        for index, page in enumerate(result["pages"])
    )

    all_text = "\n".join(
        block["text"]
        for page in result["pages"]
        for block in page["blocks"]
    )

    assert "Leave" in all_text
    assert "Accrual" in all_text
    assert "Sick Leave" in all_text


