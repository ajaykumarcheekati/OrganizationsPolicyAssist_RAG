
import re
import tiktoken

ENCODING = tiktoken.get_encoding("cl100k_base")
MAX_TOKENS = 500


def token_count(text):
    return len(ENCODING.encode(text))


def split_paragraph(text, max_tokens=MAX_TOKENS):
    """
    Split long paragraphs at sentence boundaries.
    Fall back to token-based splitting for long sentences.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())

    chunks = []
    current = ""

    for sentence in sentences:
        candidate = (
            f"{current} {sentence}".strip()
            if current else sentence
        )

        if token_count(candidate) <= max_tokens:
            current = candidate
            continue

        if current:
            chunks.append(current)
            current = ""

        if token_count(sentence) <= max_tokens:
            current = sentence
        else:
            tokens = ENCODING.encode(sentence)

            for start in range(0, len(tokens), max_tokens):
                part = ENCODING.decode(
                    tokens[start:start + max_tokens]
                )
                chunks.append(part)

    if current:
        chunks.append(current)

    return chunks


def split_table(rows, max_tokens=MAX_TOKENS):
    """
    Preserve column headers when splitting large tables.
    """
    if not rows:
        return []

    headers = rows[0]
    data_rows = rows[1:]

    def render(table_rows):
        normalized = [
            [str(cell or "").replace("\n", " ").strip()
             for cell in row]
            for row in table_rows
        ]

        lines = [
            "| " + " | ".join(normalized[0]) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |"
        ]

        for row in normalized[1:]:
            lines.append("| " + " | ".join(row) + " |")

        return "\n".join(lines)

    chunks = []
    current_rows = [headers]

    for row in data_rows:
        candidate = render(current_rows + [row])

        if token_count(candidate) <= max_tokens:
            current_rows.append(row)
            continue

        if len(current_rows) > 1:
            chunks.append(render(current_rows))
            current_rows = [headers]

        single_row_table = render([headers, row])

        if token_count(single_row_table) > max_tokens:
            raise ValueError(
                "A single table row exceeds the token budget. "
                "Needs special handling."
            )

        current_rows.append(row)

    if len(current_rows) > 1:
        chunks.append(render(current_rows))

    return chunks

if __name__ == "__main__":
    pto_rows = [
        ["Years of Service", "Annual PTO Entitlement (Days)"],
        ["0 - 2 years", "18"],
        ["2 - 5 years", "22"],
        ["5+ years", "25"]
    ]

    table_chunks = split_table(pto_rows, max_tokens=100)

    print("Table chunks:", len(table_chunks))

    for i, chunk in enumerate(table_chunks, 1):
        print(f"\nChunk {i}")
        print(chunk)
        print("Tokens:", token_count(chunk))