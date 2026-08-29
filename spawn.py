import argparse
import json
import time
from typing import Any, Dict, Optional
import requests


class SpawnError(Exception):
    """Custom exception for Spawn OS SDK errors."""

    pass


class Agent:
    """Python Client SDK for interacting with Spawn OS Orchestrator."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        api_key: Optional[str] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {"Content-Type": "application/json"}
        if api_key:
            self.headers["Authorization"] = f"Bearer {api_key}"

    def execute(
        self, prompt: str, poll_interval: float = 0.5, timeout: float = 60.0
    ) -> Dict[str, Any]:
        """Submits a task prompt to Spawn OS and synchronously waits for completion."""
        # 1. Dispatch task to Spawn API
        run_url = f"{self.base_url}/api/agent/run"
        try:
            response = requests.post(
                run_url,
                json={"prompt": prompt},
                headers=self.headers,
                timeout=10,
            )
            response.raise_for_status()
            task_info = response.json()
        except requests.RequestException as e:
            raise SpawnError(f"Failed to connect to Spawn OS backend: {e}")

        task_id = task_info.get("task_id")
        if not task_id:
            raise SpawnError(
                "Malformed backend response: Missing 'task_id'."
            )

        # 2. Poll until completion or timeout
        task_url = f"{self.base_url}/api/agent/task/{task_id}"
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                poll_resp = requests.get(
                    task_url, headers=self.headers, timeout=5
                )
                poll_resp.raise_for_status()
                task_data = poll_resp.json()

                status = task_data.get("status")

                if status == "completed":
                    return task_data.get("result", {})
                elif status == "failed":
                    error_msg = task_data.get("result", {}).get(
                        "error", "Task execution failed."
                    )
                    raise SpawnError(f"Task execution failed: {error_msg}")

            except requests.RequestException as e:
                raise SpawnError(f"Error polling task status: {e}")

            time.sleep(poll_interval)

        raise SpawnError(
            f"Task '{task_id}' timed out after {timeout} seconds.")


# --- CLI Interface ---
def main():
    parser = argparse.ArgumentParser(
        description="Spawn OS Command Line Interface"
    )
    parser.add_argument("prompt", type=str, help="Task prompt to execute")
    parser.add_argument(
        "--url",
        type=str,
        default="http://127.0.0.1:8000",
        help="Spawn OS base API URL",
    )
    parser.add_argument(
        "--json", action="store_true", help="Output full JSON response"
    )

    args = parser.parse_args()

    agent = Agent(base_url=args.url)
    print(f"🚀 [Spawn CLI] Dispatching task: '{args.prompt}'")

    try:
        start_time = time.time()
        result = agent.execute(args.prompt)
        elapsed = round(time.time() - start_time, 2)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"✅ Finished in {elapsed}s (Source: {result.get('source')})")
            print("-" * 50)
            print("STDOUT:")
            print(result.get("stdout", "").strip())
            if result.get("stderr"):
                print("-" * 50)
                print("STDERR:")
                print(result.get("stderr", "").strip())

    except SpawnError as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    main()
