
import sys
import time
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(BASE / "retrieval"))
sys.path.insert(0, str(BASE / "rag"))

from retrieve_policy import retrieve
from policy_rag import answer_question
from eval_dataset import TEST_CASES

OUTPUT = Path("data/evaluation/results.csv")


def evaluate():
    rows = []

    for test in TEST_CASES:
        question = test["question"]
        expected = test["expected_section"]

        print(f"\nRunning {test['id']}: {question}")

        start = time.perf_counter()

        retrieved = retrieve(question, top_k=3)

        # Uses the same natural-language query as
        # the actual RAG pipeline.
        answer = answer_question(question)

        latency = time.perf_counter() - start

        retrieved_sections = [
            r["parent_id"] for r in retrieved
        ]

        # Our current retrieve() does not return
        # section_number, so match it through
        # the parent section lookup.
        import json

        parents = json.loads(
            Path(
                "data/parsed/leave_policy_chunks.json"
            ).read_text(encoding="utf-8")
        )

        section_lookup = {
            p["chunk_id"]: p["section_number"]
            for p in parents
        }

        section_ranks = [
            section_lookup[pid]
            for pid in retrieved_sections
        ]

        if expected is None:
            recall_at_3 = None
        else:
            recall_at_3 = int(
                expected in section_ranks
            )

        answer_lower = answer.lower()

        # Diagnostic only: not a reliable
        # correctness or groundedness score.
        term_match = (
            all(
                term in answer_lower
                for term in test["expected_terms"]
            )
            if test["expected_terms"]
            else None
        )

        row = {
            "id": test["id"],
            "type": test["type"],
            "question": question,
            "expected_section": expected,
            "retrieved_sections": "|".join(section_ranks),
            "recall_at_3": recall_at_3,
            "term_match": term_match,
            "latency_seconds": round(latency, 2),
            "answer": answer
        }

        rows.append(row)

        print("Retrieved:", section_ranks)
        print("Recall@3:", recall_at_3)
        print("Answer:", answer)
        print("Latency:", round(latency, 2), "seconds")

    OUTPUT.parent.mkdir(
        parents=True, exist_ok=True
    )

    with OUTPUT.open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=rows[0].keys()
        )
        writer.writeheader()
        writer.writerows(rows)

    scored = [
        r["recall_at_3"]
        for r in rows
        if r["recall_at_3"] is not None
    ]

    recall = sum(scored) / len(scored)

    print("\n========== SUMMARY ==========")
    print("Total tests:", len(rows))
    print("Retrieval Recall@3:", f"{recall:.1%}")
    print("Results saved:", OUTPUT)


if __name__ == "__main__":
    evaluate()
