import time
import requests

BASE_URL = "http://127.0.0.1:8000"

# Define the goal for our ReAct agent
prompt = (
    "Generate a single-file Apple-style minimalist landing page HTML "
    "with modern CSS, a dark sleek hero section, bold typography, "
    "a glowing product title for 'Spawn Vision', and responsive container styling. "
    "Print the complete raw HTML document string to stdout using print()."
)

print(f"🚀 Submitting goal to Spawn OS Agent:\n'{prompt}'\n")

# Send request to trigger the background task
response = requests.post(f"{BASE_URL}/api/agent/run", json={"prompt": prompt})

if response.status_code != 200:
    print(f"❌ Failed to queue task: {response.text}")
    exit(1)

data = response.json()
task_id = data["task_id"]
print(f"✅ Task successfully queued! Task ID: {task_id}")
print("=" * 60)

# Poll the task status until complete
print("⏳ Polling task execution status...")
while True:
    status_response = requests.get(f"{BASE_URL}/api/agent/tasks/{task_id}")
    task_info = status_response.json()
    status = task_info.get("status")

    print(f"Status: {status}")

    if status in ["completed", "failed"]:
        print("\n🎉 Execution Finished!")
        print("=" * 60)
        print("AGENT OUTPUT / RESULT:")
        print("=" * 60)
        print(task_info.get("result"))
        break

    time.sleep(2)
