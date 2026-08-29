import json
from typing import List
from pydantic import BaseModel, Field


class SubTask(BaseModel):
    step_number: int
    task_type: str = Field(
        description="Category e.g., 'data_fetch', 'database_write', 'summary'")
    description: str = Field(description="Clear objective for the sub-agent")
    risk_tier: str = Field(description="LOW, MEDIUM, or HIGH risk")
    required_permissions: List[str] = Field(
        description="e.g., ['read_only'], ['db_write'], ['external_http']")


class TaskDecomposition(BaseModel):
    original_goal: str
    total_steps: int
    subtasks: List[SubTask]


class MetaOrchestrator:
    """Layer 1: Breaks complex goals into risk-aware atomic subtasks."""

    @staticmethod
    def get_decomposition_prompt(user_goal: str) -> str:
        return f"""
You are the Meta-Orchestrator for Spawn OS.
Decompose the following user goal into a structured sequence of atomic subtasks.

User Goal: "{user_goal}"

Rules:
1. Assign a risk_tier to each step: 'LOW' (read/summary), 'MEDIUM' (internal API), 'HIGH' (financial, database mutation, external write).
2. Declare minimum required permissions for each subtask.
3. Return raw JSON matching this structure:
{{
  "original_goal": "{user_goal}",
  "total_steps": 2,
  "subtasks": [
    {{
      "step_number": 1,
      "task_type": "data_fetch",
      "description": "Fetch user metrics from internal DB",
      "risk_tier": "LOW",
      "required_permissions": ["read_only"]
    }},
    {{
      "step_number": 2,
      "task_type": "database_write",
      "description": "Update user account status",
      "risk_tier": "HIGH",
      "required_permissions": ["db_write"]
    }}
  ]
}}
"""

    @staticmethod
    def parse_decomposition(raw_llm_response: str) -> TaskDecomposition:
        """Parses and validates LLM output into typed Pydantic models."""
        try:
            # Clean JSON formatting wrappers if returned by LLM
            clean_json = raw_llm_response.replace(
                "```json", "").replace("```", "").strip()
            data = json.loads(clean_json)
            return TaskDecomposition(**data)
        except Exception as e:
            # Fallback deterministic decomposition if LLM output fails
            return TaskDecomposition(
                original_goal=raw_llm_response,
                total_steps=1,
                subtasks=[
                    SubTask(
                        step_number=1,
                        task_type="general_execution",
                        description=raw_llm_response,
                        risk_tier="MEDIUM",
                        required_permissions=["read_only"]
                    )
                ]
            )
