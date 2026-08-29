import os
from dotenv import load_dotenv
from openai import OpenAI
from registry import registry
from sandbox import run_safe_execution
from tasks import set_task

load_dotenv()

GEMINI_API_KEY = (
    os.getenv("GEMINI_API_KEY")
    or os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENAI_API_KEY")
)


class ReActAgent:

    def __init__(self):
        if not GEMINI_API_KEY:
            raise ValueError(
                "❌ GEMINI_API_KEY is missing! Ensure GEMINI_API_KEY is defined in your .env file."
            )

        self.client = OpenAI(
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key=GEMINI_API_KEY,
        )

    def generate_code(self, prompt: str, error_context: str = "") -> str:
        system_msg = (
            "You are a Python tool generator for Spawn OS.\n"
            "Output ONLY valid, executable Python code. Use standard print() for output.\n"
            "CRITICAL REQUIREMENT: Keep generated string variables concise and ensure all multi-line triple quotes (''' or \"\"\") are properly closed to avoid SyntaxErrors.\n"
            "Do NOT include markdown code blocks (```python) or explanations."
        )
        if error_context:
            system_msg += f"\n\nFIX THIS PREVIOUS RUNTIME / SYNTAX ERROR:\n{error_context}"

        response = self.client.chat.completions.create(
            model="gemini-3.6-flash",
            max_tokens=4096,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
        )
        raw = response.choices[0].message.content.strip()
        return raw.replace("```python", "").replace("```", "").strip()

    def solve_task(
        self, task_id: str, prompt: str, max_retries: int = 3
    ) -> dict:
        # 1. Semantic Cache Check
        try:
            matched = registry.find_best_match(prompt)
            if matched:
                res = run_safe_execution(matched["code"])
                if res["exit_code"] == 0:
                    res["source"] = "cache"
                    set_task(task_id, "completed", res)
                    return res
        except Exception as e:
            print(f" Cache check skipped: {e}")

        # 2. ReAct Generation & Self-Repair Loop
        error_context = ""
        for attempt in range(max_retries):
            try:
                code = self.generate_code(prompt, error_context)
                res = run_safe_execution(code)

                if res["exit_code"] == 0:
                    registry.register_capability(prompt, code)
                    res["source"] = f"generated_on_attempt_{attempt + 1}"
                    set_task(task_id, "completed", res)
                    return res

                error_context = f"Code generated:\n{code}\n\nExecution failed with stderr:\n{res['stderr']}"
            except Exception as e:
                error_context = f"Attempt {attempt + 1} exception: {str(e)}"

        failed_res = {
            "status": "failed",
            "error": "Max retries reached without successful execution.",
            "final_stderr": error_context,
        }
        set_task(task_id, "failed", failed_res)
        return failed_res


agent_instance = ReActAgent()
