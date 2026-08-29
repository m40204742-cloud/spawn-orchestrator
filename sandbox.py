import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from typing import Optional
from fastapi import HTTPException

DOCKER_AVAILABLE = False
docker_client = None

try:
    import docker
    docker_client = docker.from_env()
    docker_client.ping()
    DOCKER_AVAILABLE = True
except Exception:
    DOCKER_AVAILABLE = False


class HardenedASTAnalyzer(ast.NodeVisitor):
    FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
    FORBIDDEN_IMPORTS = {"os", "sys", "subprocess", "shutil", "socket", "pty"}

    def __init__(self):
        self.violations = []

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name.split(".")[0] in self.FORBIDDEN_IMPORTS:
                self.violations.append(
                    f"Forbidden import attempt: '{alias.name}'")
        self.generic_visit(node)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id in self.FORBIDDEN_CALLS:
            self.violations.append(
                f"Forbidden function call: '{node.func.id}'")
        self.generic_visit(node)

    def validate(self, code: str) -> list[str]:
        try:
            tree = ast.parse(code)
            self.visit(tree)
            return self.violations
        except SyntaxError as e:
            return [f"Syntax Error: {e.msg} at line {e.lineno}"]


def execute_in_subprocess(code: str, timeout_seconds: int = 5) -> dict:
    start_time = time.time()
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = tmp.name

    try:
        res = subprocess.run([sys.executable, tmp_path],
                             capture_output=True, text=True, timeout=timeout_seconds)
        duration = round((time.time() - start_time) * 1000, 2)
        return {"stdout": res.stdout, "stderr": res.stderr, "exit_code": res.returncode, "execution_time_ms": duration}
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Execution timed out.", "exit_code": 124, "execution_time_ms": timeout_seconds * 1000}
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def run_safe_execution(code: str, inputs: Optional[dict] = None) -> dict:
    if inputs is None:
        inputs = {}

    analyzer = HardenedASTAnalyzer()
    violations = analyzer.validate(code)
    if violations:
        return {"stdout": "", "stderr": f"Security Violations: {violations}", "exit_code": 1}

    inputs_header = f"INPUTS = {json.dumps(inputs)}\n\n"
    full_code = inputs_header + code

    return execute_in_subprocess(full_code)
