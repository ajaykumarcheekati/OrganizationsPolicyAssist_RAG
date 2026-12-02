
from sentence_transformers import CrossEncoder
from retrieve_policy import retrieve

MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


def rerank(question, candidate_count=10, top_k=3):
    candidates = retrieve(
        question,
        top_k=candidate_count
    )

    model = CrossEncoder(MODEL, device="cpu")

    pairs = [
        (question, candidate["text"])
        for candidate in candidates
    ]

    scores = model.predict(pairs)

    for candidate, score in zip(candidates, scores):
        candidate["rerank_score"] = float(score)

    return sorted(
        candidates,
        key=lambda c: c["rerank_score"],
        reverse=True
    )[:top_k]


if __name__ == "__main__":
    question = (
        "How many PTO days does an employee "
        "with 3 years of service receive?"
    )

    results = rerank(question)

    print("\nQUESTION:", question)

    for rank, result in enumerate(results, 1):
        print(f"\nRANK {rank}")
        print("Section:", result["section"])
        print("Pages:", result["pages"])
        print("Vector distance:", round(result["distance"], 4))
        print("Rerank score:", round(result["rerank_score"], 4))
        print("Text:", result["text"][:600])
