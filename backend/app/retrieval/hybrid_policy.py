
import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi
from retrieve_policy import retrieve

CHILDREN_PATH = Path(
    "data/parsed/leave_policy_packed_children.json"
)

def tokenize(text):
    return re.findall(r"\b\w+\b", text.lower())


def bm25_search(question, top_k=10):
    children = json.loads(
        CHILDREN_PATH.read_text(encoding="utf-8")
    )

    corpus = [
        tokenize(child["text"])
        for child in children
    ]

    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(tokenize(question))

    ranked = sorted(
        zip(children, scores),
        key=lambda item: item[1],
        reverse=True
    )

    return [
        {
            "parent_id": child["parent_id"],
            "section_number": child["section_number"],
            "bm25_score": float(score)
        }
        for child, score in ranked[:top_k]
    ]


def hybrid_search(question, top_k=5):
    vector_results = retrieve(question, top_k=20)
    lexical_results = bm25_search(question, top_k=20)

    fused = {}
    RRF_K = 60

    for rank, result in enumerate(vector_results, 1):
        parent_id = result["parent_id"]
        fused[parent_id] = fused.get(parent_id, 0) + (
            1 / (RRF_K + rank)
        )

    for rank, result in enumerate(lexical_results, 1):
        parent_id = result["parent_id"]
        fused[parent_id] = fused.get(parent_id, 0) + (
            1 / (RRF_K + rank)
        )

    parents = json.loads(
        Path(
            "data/parsed/leave_policy_chunks.json"
        ).read_text(encoding="utf-8")
    )

    parent_lookup = {
        parent["chunk_id"]: parent
        for parent in parents
    }

    ranked = sorted(
        fused.items(),
        key=lambda item: item[1],
        reverse=True
    )

    return [
        {
            "section_number":
                parent_lookup[parent_id]["section_number"],
            "section":
                parent_lookup[parent_id]["section_title"],
            "pages":
                parent_lookup[parent_id]["pages"],
            "rrf_score": score,
            "text":
                parent_lookup[parent_id]["text"]
        }
        for parent_id, score in ranked[:top_k]
    ]


if __name__ == "__main__":
    question = (
        "How many PTO days does an employee "
        "with 3 years of service receive?"
    )

    print("\nBM25 RESULTS")
    for rank, result in enumerate(
        bm25_search(question, top_k=5), 1
    ):
        print(
            rank,
            result["section_number"],
            round(result["bm25_score"], 4)
        )

    print("\nHYBRID RESULTS")
    for rank, result in enumerate(
        hybrid_search(question, top_k=5), 1
    ):
        print(
            rank,
            result["section_number"],
            result["section"],
            round(result["rrf_score"], 5)
        )
