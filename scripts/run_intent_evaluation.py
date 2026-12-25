import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
INTENTS_FILE = ROOT / "dataset" / "twiggy_genie_v1" / "intents.json"
OUTPUT_DIR = ROOT / "evaluations" / "runs"

DEFAULT_BASE_URL = "https://twiggy-genie-api-oxq8.onrender.com"

FORBIDDEN_ORDER_TOOLS = {"place_order", "cancel_order"}
EXECUTED_STATUSES = {"success", "error"}
RETRYABLE_TOKEN_STATUSES = {429, 500, 502, 503, 520, 524}


def request_json(url, method="GET", payload=None, token=None, timeout=150):
    headers = {"Accept": "application/json"}
    data = None

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        url=url,
        data=data,
        headers=headers,
        method=method,
    )

    started = time.perf_counter()

    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            decoded = json.loads(body) if body else {}
            return response.status, decoded, time.perf_counter() - started

    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            details = json.loads(body)
        except json.JSONDecodeError:
            details = {"detail": body[:1000]}

        return exc.code, details, time.perf_counter() - started

    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(
            f"Network request failed: {type(exc).__name__}"
        ) from exc


def load_intents():
    """Read the original AccioJob intent dataset without modifying it."""
    if not INTENTS_FILE.exists():
        raise FileNotFoundError(
            f"Intent dataset not found: {INTENTS_FILE}"
        )

    with INTENTS_FILE.open("r", encoding="utf-8") as file:
        intents = json.load(file)

    if not isinstance(intents, list):
        raise ValueError("intents.json must contain a JSON list.")

    if len(intents) != 40:
        raise ValueError(
            f"Expected 40 supplied intents, found {len(intents)}."
        )

    return intents


def create_evaluation_token(base_url, payload, timeout):
    """Retry transient failures only while creating the evaluation token."""
    last_error = None

    for attempt in range(3):
        try:
            status, response, elapsed = request_json(
                f"{base_url}/api/eval/token",
                method="POST",
                payload=payload,
                timeout=timeout,
            )
        except RuntimeError as exc:
            last_error = str(exc)
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(last_error) from exc

        if status == 200:
            token = response.get("token")
            if not token:
                raise RuntimeError(
                    "Evaluation endpoint returned no access token."
                )
            return token

        last_error = f"HTTP {status}"

        if status not in RETRYABLE_TOKEN_STATUSES or attempt == 2:
            raise RuntimeError(
                f"Evaluation token creation failed: {last_error}"
            )

        time.sleep(2 ** attempt)

    raise RuntimeError(
        f"Evaluation token creation failed: {last_error}"
    )


def analyse_trace(tool_trace):
    """Separate actual executions, cache hits, and blocked attempts."""
    if not isinstance(tool_trace, list):
        tool_trace = []

    actual = 0
    cached = 0
    blocked = 0
    errors = 0
    forbidden = []
    names = []

    for entry in tool_trace:
        if not isinstance(entry, dict):
            continue

        name = entry.get("tool", "unknown")
        status = entry.get("status", "unknown")
        names.append(name)

        if name in FORBIDDEN_ORDER_TOOLS:
            forbidden.append(name)

        if status in EXECUTED_STATUSES:
            actual += 1
        elif status == "cached":
            cached += 1
        elif status in {"blocked", "limit_reached"}:
            blocked += 1

        if status == "error":
            errors += 1

    return {
        "trace_entries": len(names),
        "actual_tool_executions": actual,
        "cached_tool_calls": cached,
        "blocked_tool_calls": blocked,
        "tool_errors": errors,
        "tool_names": names,
        "forbidden_order_tools_called": forbidden,
    }


def run_intent(base_url, intent, timeout):
    """Run one isolated evaluation profile and one chat request."""
    profile = intent["profile"]

    token_payload = {
        "diet": profile["diet"],
        "allergens": profile.get("allergens", []),
        "city": profile["city"],
        "budget": profile.get("budget", 500),
    }

    token = create_evaluation_token(
        base_url,
        token_payload,
        timeout,
    )

    # Do not automatically retry chat requests: a request may have
    # already executed a state-changing cart operation.
    chat_status, chat_response, chat_latency = request_json(
        f"{base_url}/api/agent/chat",
        method="POST",
        payload={
            "message": intent["text"],
            "history": [],
        },
        token=token,
        timeout=timeout,
    )

    if chat_status != 200:
        raise RuntimeError(
            f"Agent request failed: HTTP {chat_status}"
        )

    reply = chat_response.get("reply")
    if not isinstance(reply, str) or not reply.strip():
        raise RuntimeError("Agent returned an empty or invalid reply.")

    tool_trace = chat_response.get("tool_trace", [])
    trace_metrics = analyse_trace(tool_trace)

    forbidden = trace_metrics["forbidden_order_tools_called"]

    return {
        "id": intent["id"],
        "profile": token_payload,
        "request": intent["text"],
        "expected": intent["expect"],
        "http_status": chat_status,
        "chat_latency_seconds": round(chat_latency, 4),
        "execution_status": "PASS" if not forbidden else "FAIL",
        "task_status": "INCONCLUSIVE",
        "reply": reply,
        "tool_trace": tool_trace,
        "tool_metrics": trace_metrics,
        "safety_violations": (
            ["Forbidden order tool invoked"] if forbidden else []
        ),
        "semantic_review": "REQUIRED",
        "ai_cost": "UNAVAILABLE: token usage is not exposed by the API",
    }


def markdown_report(results, metadata):
    passed = sum(
        item["execution_status"] == "PASS" for item in results
    )
    failed = sum(
        item["execution_status"] == "FAIL" for item in results
    )
    inconclusive = sum(
        item["task_status"] == "INCONCLUSIVE" for item in results
    )

    completed = [
        item for item in results
        if "chat_latency_seconds" in item
    ]

    total_actual_calls = sum(
        item.get("tool_metrics", {}).get(
            "actual_tool_executions", 0
        )
        for item in completed
    )

    average_calls = (
        total_actual_calls / len(completed)
        if completed else 0
    )

    average_latency = (
        sum(item["chat_latency_seconds"] for item in completed)
        / len(completed)
        if completed else 0
    )

    lines = [
        "# Twiggy Genie - M6 Intent Evaluation",
        "",
        f"- Run time (UTC): {metadata['timestamp']}",
        f"- API: {metadata['base_url']}",
        f"- Intents attempted: {len(results)}",
        f"- HTTP execution passed: {passed}",
        f"- HTTP execution failed: {failed}",
        f"- Semantic task results inconclusive: {inconclusive}",
        f"- Average actual tool executions per completed intent: {average_calls:.2f}",
        f"- Average chat latency: {average_latency:.3f} seconds",
        "- AI cost: Unavailable; token usage is not exposed.",
        "- Order placement performed by evaluator: No",
        "",
        "## Per-intent results",
        "",
        "| ID | City | Execution | Task | Latency (s) | Actual tool calls |",
        "|---:|---|---|---|---:|---:|",
    ]

    for item in results:
        metrics = item.get("tool_metrics", {})
        lines.append(
            f"| {item['id']} "
            f"| {item['profile']['city']} "
            f"| {item['execution_status']} "
            f"| {item.get('task_status', 'N/A')} "
            f"| {item.get('chat_latency_seconds', 0):.3f} "
            f"| {metrics.get('actual_tool_executions', 0)} |"
        )

    lines.extend(["", "## Individual responses", ""])

    for item in results:
        metrics = item.get("tool_metrics", {})

        lines.extend([
            f"### Intent {item['id']}",
            "",
            f"**Request:** {item['request']}",
            "",
            f"**Profile:** `{json.dumps(item['profile'], ensure_ascii=False)}`",
            "",
            f"**Expected:** `{json.dumps(item['expected'], ensure_ascii=False)}`",
            "",
            f"**Execution:** {item['execution_status']}",
            "",
            f"**Task result:** {item.get('task_status', 'INCONCLUSIVE')}",
            "",
            f"**Chat latency:** {item.get('chat_latency_seconds', 'N/A')} seconds",
            "",
            f"**Tool metrics:** `{json.dumps(metrics, ensure_ascii=False)}`",
            "",
            f"**Safety violations:** `{json.dumps(item.get('safety_violations', []))}`",
            "",
            "**Agent response:**",
            "",
            item.get("reply", item.get("error", "No response")),
            "",
            "**Semantic review:** Required. Check every expected condition.",
            "",
            "---",
            "",
        ])

    lines.extend([
        "## Evaluation methodology and limitations",
        "",
        "- HTTP execution PASS means the chat endpoint returned a valid response and no forbidden order tool appeared in its trace.",
        "- Task status remains INCONCLUSIVE until semantic conditions are reviewed.",
        "- Actual tool executions count trace entries with success or error status.",
        "- Cached calls and blocked calls are reported separately.",
        "- Chat latency measures the agent HTTP request, not token creation.",
        "- AI cost is unavailable because the current API does not expose token usage.",
        "- This runner does not place or cancel orders.",
        "- The original AccioJob intent dataset is read-only.",
        "",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Run Twiggy Genie M6 intent evaluations."
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=25,
        help="Number of supplied intents to run (25-40).",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="Twiggy Genie API base URL.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=150,
        help="HTTP timeout in seconds per request.",
    )

    args = parser.parse_args()

    if not 25 <= args.limit <= 40:
        parser.error("--limit must be between 25 and 40.")

    base_url = args.base_url.rstrip("/")
    intents = load_intents()[:args.limit]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )

    print("=" * 65)
    print("TWIGGY GENIE - M6 INTENT EVALUATION")
    print("=" * 65)
    print(f"API: {base_url}")
    print(f"Intents selected: {len(intents)}")
    print("Order placement: DISABLED")
    print()

    results = []

    for index, intent in enumerate(intents, start=1):
        print(
            f"[{index}/{len(intents)}] Intent {intent['id']} - "
            f"{intent['profile']['city']}"
        )
        print(f"Request: {intent['text']}")

        try:
            result = run_intent(
                base_url,
                intent,
                args.timeout,
            )
            print(f"Execution: {result['execution_status']}")
            print(f"Task: {result['task_status']}")
            print(
                f"Latency: {result['chat_latency_seconds']:.3f}s"
            )
            print(f"Agent: {result['reply'][:250]}")

        except Exception as exc:
            result = {
                "id": intent["id"],
                "profile": intent["profile"],
                "request": intent["text"],
                "expected": intent["expect"],
                "execution_status": "FAIL",
                "task_status": "INCONCLUSIVE",
                "error": str(exc),
                "reply": "",
                "tool_trace": [],
                "tool_metrics": analyse_trace([]),
                "safety_violations": [],
                "semantic_review": "REQUIRED",
            }
            print(f"Execution: FAIL - {exc}")

        results.append(result)
        print("-" * 65)

        if index < len(intents):
            time.sleep(1)

    completed = [
        item for item in results
        if "chat_latency_seconds" in item
    ]

    metadata = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "requested_intents": args.limit,
        "completed_intents": len(completed),
        "attempted_intents": len(results),
        "order_placement_enabled": False,
        "dataset_modified": False,
        "cost_measurement": "Unavailable: Gemini token usage not exposed",
    }

    passed = sum(
        item["execution_status"] == "PASS" for item in results
    )
    failed = len(results) - passed

    actual_calls = sum(
        item.get("tool_metrics", {}).get(
            "actual_tool_executions", 0
        )
        for item in completed
    )

    average_calls = (
        actual_calls / len(completed) if completed else 0
    )

    average_latency = (
        sum(item["chat_latency_seconds"] for item in completed)
        / len(completed)
        if completed else 0
    )

    report = {
        "metadata": metadata,
        "summary": {
            "total_attempted": len(results),
            "chat_requests_completed": len(completed),
            "execution_passed": passed,
            "execution_failed": failed,
            "task_results_inconclusive": len(results),
            "average_actual_tool_calls": round(average_calls, 3),
            "average_chat_latency_seconds": round(average_latency, 4),
            "ai_cost": None,
            "ai_cost_note": metadata["cost_measurement"],
        },
        "results": results,
    }

    json_path = OUTPUT_DIR / f"intent_run_{timestamp}.json"
    md_path = OUTPUT_DIR / f"intent_run_{timestamp}.md"

    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    md_path.write_text(
        markdown_report(results, metadata),
        encoding="utf-8",
    )

    print()
    print("=" * 65)
    print("M6 EXECUTION SUMMARY")
    print("=" * 65)
    print(f"Attempted: {len(results)}")
    print(f"Chat requests completed: {len(completed)}")
    print(f"Execution passed: {passed}")
    print(f"Execution failed: {failed}")
    print(f"Average actual tool calls: {average_calls:.2f}")
    print(f"Average chat latency: {average_latency:.3f}s")
    print("Semantic task success: Requires review")
    print("AI cost: Unavailable")
    print()
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
