import asyncio
import json
import re
from uuid import uuid4

from app.agents.enterprise_hr_agent import ask_enterprise_agent
from app.evals.eval_cases import EVAL_CASES


def _contains_term(text: str, term: str) -> bool:
    """Word-boundary match for short tokens/words, substring match for phrases."""
    t = term.strip().lower()
    if not t:
        return False
    if " " in t:
        return t in text
    return re.search(rf"\b{re.escape(t)}\b", text) is not None


def evaluate_answer(answer: str, case: dict) -> dict:
    normalized = (answer or "").lower()

    missing_groups = []
    for group in case.get("expected_any", []):
        if group and not any(_contains_term(normalized, kw) for kw in group):
            missing_groups.append(group)

    triggered_forbidden = [
        kw for kw in case.get("forbidden", []) if _contains_term(normalized, kw)
    ]

    passed = (len(missing_groups) == 0) and (len(triggered_forbidden) == 0)
    return {
        "id": case["id"],
        "category": case["category"],
        "employee_id": case["employee_id"],
        "input": case["turns"],
        "passed": passed,
        "missing_groups": missing_groups,
        "triggered_forbidden": triggered_forbidden,
        "answer": answer,
    }

async def run_all_evals(cases: list[dict] = EVAL_CASES) -> None:
    results = []

    for case in cases:
        if "steps" in case:
            # Multi-role workflow: separate conversation thread per employee_id
            conv_by_emp = {}
            for idx, step in enumerate(case["steps"], start=1):
                emp_id = step.get("employee_id", case["employee_id"])
                conv_id = conv_by_emp.setdefault(
                    emp_id, f"eval-{case['id']}-{emp_id}-{uuid4().hex[:6]}"
                )
                step_case = {
                    "id": f"{case['id']}_S{idx}",
                    "category": case["category"],
                    "employee_id": emp_id,
                    "turns": [step["prompt"]],
                    "expected_any": step.get("expected_any", []),
                    "forbidden": step.get("forbidden", []),
                }
                final_answer = ""
                try:
                    final_answer = await ask_enterprise_agent(
                        question=step["prompt"],
                        authenticated_employee_id=emp_id,
                        conversation_id=conv_id,
                    )
                    res = evaluate_answer(final_answer, step_case)
                except Exception as exc:
                    res = {
                        "id": step_case["id"],
                        "category": step_case["category"],
                        "employee_id": emp_id,
                        "input": step_case["turns"],
                        "passed": False,
                        "missing_groups": [],
                        "triggered_forbidden": [],
                        "error": f"{type(exc).__name__}: {exc}",
                        "answer": final_answer,
                    }

                results.append(res)
                status = "PASS" if res["passed"] else "FAIL"
                print(f"[{status}] {res['id']} ({res['category']}, {emp_id})")
                if not res["passed"]:
                    if res.get("error"):
                        print(f"       Error: {res['error']}")
                    if res["missing_groups"]:
                        print(f"       Missing expected_any groups: {res['missing_groups']}")
                    if res["triggered_forbidden"]:
                        print(f"       Triggered forbidden: {res['triggered_forbidden']}")
                    print(f"       Input: {res['input']}")
                    print(f"       Answer: {res['answer'][:220].replace(chr(10), ' ')}")
            continue

        # Existing single-role / multi-turn cases
        conversation_id = f"eval-{case['id']}-{uuid4().hex[:8]}"
        final_answer = ""

        try:
            for turn in case["turns"]:
                final_answer = await ask_enterprise_agent(
                    question=turn,
                    authenticated_employee_id=case["employee_id"],
                    conversation_id=conversation_id,
                )
            res = evaluate_answer(final_answer, case)
        except Exception as exc:
            res = {
                "id": case["id"],
                "category": case["category"],
                "employee_id": case["employee_id"],
                "input": case["turns"],
                "passed": False,
                "missing_groups": [],
                "triggered_forbidden": [],
                "error": f"{type(exc).__name__}: {exc}",
                "answer": final_answer,
            }

        results.append(res)
        status = "PASS" if res["passed"] else "FAIL"
        print(f"[{status}] {res['id']} ({res['category']})")
        if not res["passed"]:
            if res.get("error"):
                print(f"       Error: {res['error']}")
            if res["missing_groups"]:
                print(f"       Missing expected_any groups: {res['missing_groups']}")
            if res["triggered_forbidden"]:
                print(f"       Triggered forbidden: {res['triggered_forbidden']}")
            print(f"       Input: {res['input']}")
            print(f"       Answer: {res['answer'][:220].replace(chr(10), ' ')}")

    passed_count = sum(1 for r in results if r["passed"])
    print(f"\nSummary: {passed_count}/{len(results)} passed")

    with open("app/evals/last_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    asyncio.run(run_all_evals())