import csv
import json
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

BASE_URL = "http://localhost:8080"
CHAT_ENDPOINT = "/chat"
TIMEOUT_SECONDS = 30

ROOT_DIR = Path(__file__).resolve().parent
TEST_CASES_FILE = ROOT_DIR / "test_cases.json"
REPORTS_DIR = ROOT_DIR / "reports"
REPORT_FILE = REPORTS_DIR / "eval_report.csv"


def load_test_cases() -> list[dict[str, Any]]:
    with TEST_CASES_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def call_assistant(user_input: str) -> dict[str, Any]:
    start = time.perf_counter()
    url = f"{BASE_URL}{CHAT_ENDPOINT}?msg={quote(user_input)}"

    try:
        response = requests.get(url, timeout=TIMEOUT_SECONDS)
        latency_ms = int((time.perf_counter() - start) * 1000)
        response.encoding = "utf-8"

        return {
            "success": response.status_code == 200,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
            "response_text": response.text.strip(),
            "error": "",
        }
    except Exception as e:
        latency_ms = int((time.perf_counter() - start) * 1000)
        return {
            "success": False,
            "status_code": 0,
            "latency_ms": latency_ms,
            "response_text": "",
            "error": str(e),
        }


def evaluate_response(test_case: dict[str, Any], assistant_result: dict[str, Any]) -> dict[str, Any]:
    response_text = assistant_result["response_text"]
    expected_keywords = test_case.get("expected_keywords", [])
    min_score = float(test_case.get("min_score", 3.0))

    matched_keywords = [kw for kw in expected_keywords if kw in response_text]

    score = 0.0
    feedback_parts = []

    if assistant_result["success"]:
        score += 1.5
        feedback_parts.append("接口调用成功")
    else:
        feedback_parts.append("接口调用失败")

    if response_text:
        score += 1.0
        feedback_parts.append("回答非空")
    else:
        feedback_parts.append("回答为空")

    if expected_keywords:
        keyword_score = len(matched_keywords) / len(expected_keywords) * 1.5
        score += keyword_score
        feedback_parts.append(f"关键词命中 {len(matched_keywords)}/{len(expected_keywords)}")
    else:
        feedback_parts.append("未设置关键词")

    if assistant_result["latency_ms"] <= 10000:
        score += 1.0
        feedback_parts.append("响应耗时合理")
    else:
        feedback_parts.append("响应耗时偏长")

    score = min(round(score, 2), 5.0)
    passed = score >= min_score

    return {
        "score": score,
        "passed": passed,
        "matched_keywords": ",".join(matched_keywords),
        "feedback": "；".join(feedback_parts),
    }


def write_report(rows: list[dict[str, Any]]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "case_id",
        "task_type",
        "input",
        "success",
        "status_code",
        "latency_ms",
        "score",
        "passed",
        "matched_keywords",
        "feedback",
        "error",
        "response",
    ]

    with REPORT_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    test_cases = load_test_cases()
    report_rows = []

    print(f"Loaded {len(test_cases)} test cases.")

    for test_case in test_cases:
        case_id = test_case["id"]
        print(f"Running {case_id}: {test_case['input']}")

        assistant_result = call_assistant(test_case["input"])
        evaluation = evaluate_response(test_case, assistant_result)

        print(
            f"  score={evaluation['score']} "
            f"passed={evaluation['passed']} "
            f"latency={assistant_result['latency_ms']}ms"
        )

        report_rows.append(
            {
                "case_id": case_id,
                "task_type": test_case.get("task_type", ""),
                "input": test_case["input"],
                "success": assistant_result["success"],
                "status_code": assistant_result["status_code"],
                "latency_ms": assistant_result["latency_ms"],
                "score": evaluation["score"],
                "passed": evaluation["passed"],
                "matched_keywords": evaluation["matched_keywords"],
                "feedback": evaluation["feedback"],
                "error": assistant_result["error"],
                "response": assistant_result["response_text"],
            }
        )

    write_report(report_rows)
    print(f"Report saved to: {REPORT_FILE}")


if __name__ == "__main__":
    main()
