
import json
import time
from pathlib import Path

import requests


API_URL = "http://127.0.0.1:8000/chat/mcp"
TEST_FILE = Path(__file__).with_name("hr_policy_test_cases.json")


def run_evaluations():
    cases = json.loads(TEST_FILE.read_text(encoding="utf-8"))
    passed = 0

    for case in cases:
        print(f"\nRunning {case['id']}...")

        start = time.perf_counter()

        try:
            response = requests.post(
                API_URL,
                json={"question": case["question"]},
                timeout=120
            )
            response.raise_for_status()

            answer = response.json()["answer"]
            elapsed = time.perf_counter() - start

            normalized = answer.lower()

            expected_ok = any(
                keyword.lower() in normalized
                for keyword in case["expected_keywords"]
            )

            forbidden_ok = all(
                keyword.lower() not in normalized
                for keyword in case["forbidden_keywords"]
            )

            success = expected_ok and forbidden_ok

            if success:
                passed += 1

            print("Result:", "PASS" if success else "FAIL")
            print(f"Latency: {elapsed:.2f}s")
            print("Answer:", answer)

        except Exception as exc:
            print("Result: ERROR")
            print("Details:", exc)

    print("\n======================")
    print(f"Passed: {passed}/{len(cases)}")
    print(f"Accuracy: {passed / len(cases):.1%}")
    print("======================")


if __name__ == "__main__":
    run_evaluations()
