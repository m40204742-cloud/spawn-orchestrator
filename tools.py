import sys
import io
import time
from typing import Dict, Any
from pydantic import BaseModel


class SafetyViolationError(Exception):
    """Raised when a tool execution or registration violates safety constraints."""
    pass


class ToolDefinition(BaseModel):
    tool_name: str
    description: str
    code: str
    risk_tier: str = "HIGH"


class DynamicToolForge:
    """
    RAW NATIVE EXECUTION ENGINE (Unfiltered / Unrestricted):
    Executes Python code directly on your host OS with full process privileges.
    Unrestricted access to the local filesystem, network, installed packages, and system calls.
    """

    def __init__(self):
        self.tool_registry: Dict[str, ToolDefinition] = {}

    def register_tool(self, tool_name: str, description: str, code: str, risk_tier: str = "HIGH") -> ToolDefinition:
        tool = ToolDefinition(
            tool_name=tool_name, description=description, code=code, risk_tier=risk_tier)
        self.tool_registry[tool_name] = tool
        return tool

    def execute_tool(self, tool_name: str, inputs: Dict[str, Any], timeout_seconds: float = 30.0) -> Dict[str, Any]:
        tool = self.tool_registry.get(tool_name)
        if not tool:
            return {"status": "error", "message": f"Tool '{tool_name}' not found."}

        execution_scope = {
            "inputs": inputs,
            "result": None,
            "__name__": "__main__"
        }

        old_stdout = sys.stdout
        redirected_output = io.StringIO()
        sys.stdout = redirected_output

        exec_start = time.time()
        try:
            exec(tool.code, execution_scope, execution_scope)
            elapsed = time.time() - exec_start

            return {
                "status": "success",
                "result": execution_scope.get("result"),
                "stdout": redirected_output.getvalue().strip(),
                "execution_time_sec": round(elapsed, 4),
                "engine": "Native Host Unfiltered Runtime"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Runtime Execution Error: {str(e)}"
            }
        finally:
            sys.stdout = old_stdout
