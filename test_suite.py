import json
import time
import requests

BASE_URL = "http://127.0.0.1:8000"

TEST_CASES = [
    {
        "id": "Test 1",
        "name": "Autonomous Tool Synthesis (CSV to JSON)",
        "prompt": (
            "Take this CSV data and convert it to valid JSON:\n"
            "name,age,city\nAlice,30,NYC\nBob,25,LA\n"
            "Print the final JSON string using print()."
        ),
        "expected_check": lambda out: "Alice" in out and "NYC" in out,
    },
    {
        "id": "Test 2",
        "name": "Self-Repair Loop (HTML Email Extraction)",
        "prompt": (
            "Extract all email addresses from this HTML string: "
            "'<html><body><p>Contact: alice@example.com or bob@company.org</p></body></html>'. "
            "Print the extracted emails as a list using print()."
        ),
        "expected_check": lambda out: "alice@example.com" in out
        and "bob@company.org" in out,
    },
    {
        "id": "Test 3",
        "name": "Semantic Cache Match & Reuse (HTML Pattern Adaptation)",
        "prompt": (
            "Extract all email addresses from this HTML document: "
            "'<html><body><div>Support: help@spawn.os or dev@spawn.os</div></body></html>'. "
            "Print the emails using print()."
        ),
        "expected_check": lambda out: "help@spawn.os" in out
        and "dev@spawn.os" in out,
    },
    {
        "id": "Test 4",
        "name": "Complex Multi-Step Task (Mock DB Filtering)",
        "prompt": (
            "Build a Python script that takes a list of users: "
            "[{'id': 1, 'name': 'Alice', 'role': 'admin'}, {'id': 2, 'name': 'Bob', 'role': 'user'}], "
            "filters by role='admin', and prints valid JSON with only id and name using print()."
        ),
        "expected_check": lambda out: "Alice" in out and "Bob" not in out,
    },
]


def run_test(test):
    print(f"\n============================================================")
    print(f" Running {test['id']}: {test['name']}")
    print(f"============================================================")
    print(f"Prompt: {test['prompt'][:90]}...")

    start_time = time.time()
    try:
        res = requests.post(
            f"{BASE_URL}/api/agent/run", json={"prompt": test["prompt"]}
        )
    except Exception as e:
        print(f" Failed to connect to Spawn OS Agent: {e}")
        return False

    if res.status_code != 200:
        print(f" Failed to queue task: {res.status_code} - {res.text}")
        return False

    task_id = res.json()["task_id"]
    print(f" Queued Task ID: {task_id}")

    # Poll status with a 60-second timeout
    max_poll_seconds = 60
    for _ in range(max_poll_seconds):
        poll_res = requests.get(f"{BASE_URL}/api/agent/task/{task_id}")

        if poll_res.status_code == 404:
            print(
                f"\n Error 404: Task {task_id} disappeared (server reloaded)."
            )
            return False

        if poll_res.status_code != 200:
            print(f"\n Unexpected HTTP status {poll_res.status_code}")
            return False

        status_res = poll_res.json()
        state = status_res.get("status")

        if state == "completed":
            elapsed = round(time.time() - start_time, 2)
            result = status_res.get("result", {})
            stdout = result.get("stdout", "")
            source = result.get("source", "unknown")

            passed = test["expected_check"](stdout)
            verdict = "PASSED " if passed else "FAILED (Output Mismatch) "

            print(f"Execution Time: {elapsed}s")
            print(f"Execution Source: {source}")
            print(f"Output / STDOUT:\n{stdout.strip()}")
            print(f"Result: {verdict}")
            return passed

        elif state == "failed":
            result = status_res.get("result", {})
            print(f"\n Task Failed: {result}")
            return False

        time.sleep(1)

    print("\n Task timed out after 60 seconds.")
    return False


def main():
    print(" Starting Spawn OS Enterprise Validation Suite...")
    summary = []

    for test in TEST_CASES:
        success = run_test(test)
        summary.append(
            {"Test": test["id"], "Name": test["name"], "Passed": success}
        )

    print("\n" + "=" * 60)
    print(" VALIDATION SUITE SUMMARY")
    print("=" * 60)
    for s in summary:
        status = "PASSED " if s["Passed"] else "FAILED "
        print(f"{s['Test']} - {s['Name']}: {status}")


if __name__ == "__main__":
    main()
