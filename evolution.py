import sqlite3
import json
import time
from typing import Dict, Any, List, Optional
from pydantic import BaseModel


class AgentBlueprint(BaseModel):
    blueprint_id: str
    parent_id: Optional[str] = None
    version: int = 1
    task_type: str
    system_prompt: str
    risk_tier: str = "MEDIUM"
    permissions: List[str] = []
    composite_score: float = 0.0
    is_blacklisted: bool = False


class SpawnedAgent(BaseModel):
    agent_id: str
    blueprint_id: str
    system_prompt: str
    risk_tier: str
    permissions: List[str]


class EvolutionaryRegistry:
    """
    SQLite-backed Evolutionary Registry:
    Persists blueprints, agent lineages, prompt mutations, and blacklists across server restarts.
    """

    def __init__(self, db_path: str = "spawn_os.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS blueprints (
                    blueprint_id TEXT PRIMARY KEY,
                    parent_id TEXT,
                    version INTEGER,
                    task_type TEXT,
                    system_prompt TEXT,
                    risk_tier TEXT,
                    permissions TEXT,
                    composite_score REAL,
                    is_blacklisted INTEGER DEFAULT 0,
                    created_at REAL
                )
            """)
            conn.commit()
        self._seed_default_blueprints()

    def _seed_default_blueprints(self):
        default_bp = AgentBlueprint(
            blueprint_id="bp_general_execution_v1",
            version=1,
            task_type="tool_execution",
            system_prompt=(
                "You are an autonomous execution agent within Spawn OS. "
                "Analyze tasks carefully, perform step-by-step reasoning, and provide precise, clean outputs."
            ),
            risk_tier="MEDIUM",
            permissions=["read_only", "dynamic_tool_exec"],
            composite_score=0.5
        )
        if not self.get_blueprint(default_bp.blueprint_id):
            self.save_blueprint(default_bp)

    def save_blueprint(self, bp: AgentBlueprint):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO blueprints 
                (blueprint_id, parent_id, version, task_type, system_prompt, risk_tier, permissions, composite_score, is_blacklisted, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                bp.blueprint_id,
                bp.parent_id,
                bp.version,
                bp.task_type,
                bp.system_prompt,
                bp.risk_tier,
                json.dumps(bp.permissions),
                bp.composite_score,
                1 if bp.is_blacklisted else 0,
                time.time()
            ))
            conn.commit()

    def get_blueprint(self, blueprint_id: str) -> Optional[AgentBlueprint]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM blueprints WHERE blueprint_id = ?", (blueprint_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return AgentBlueprint(
                blueprint_id=row["blueprint_id"],
                parent_id=row["parent_id"],
                version=row["version"],
                task_type=row["task_type"],
                system_prompt=row["system_prompt"],
                risk_tier=row["risk_tier"],
                permissions=json.loads(row["permissions"]),
                composite_score=row["composite_score"],
                is_blacklisted=bool(row["is_blacklisted"])
            )

    def get_latest_active_blueprint(self, task_type: str) -> AgentBlueprint:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM blueprints 
                WHERE task_type = ? AND is_blacklisted = 0 
                ORDER BY version DESC LIMIT 1
            """, (task_type,))
            row = cursor.fetchone()
            if row:
                return AgentBlueprint(
                    blueprint_id=row["blueprint_id"],
                    parent_id=row["parent_id"],
                    version=row["version"],
                    task_type=row["task_type"],
                    system_prompt=row["system_prompt"],
                    risk_tier=row["risk_tier"],
                    permissions=json.loads(row["permissions"]),
                    composite_score=row["composite_score"],
                    is_blacklisted=bool(row["is_blacklisted"])
                )
        return self.get_blueprint("bp_general_execution_v1")

    def spawn_agent_from_subtask(self, task_type: str, task_description: str, risk_tier: str, permissions: List[str]) -> SpawnedAgent:
        blueprint = self.get_latest_active_blueprint(task_type)
        agent_id = f"agent_v{blueprint.version}_{hex(int(time.time() * 1000))[-8:]}"

        return SpawnedAgent(
            agent_id=agent_id,
            blueprint_id=blueprint.blueprint_id,
            system_prompt=blueprint.system_prompt,
            risk_tier=risk_tier,
            permissions=permissions
        )

    def mutate_and_evolve(self, agent_id: str, feedback: str, current_score: float) -> AgentBlueprint:
        latest_bp = self.get_latest_active_blueprint("tool_execution")
        new_version = latest_bp.version + 1
        new_blueprint_id = f"bp_general_execution_v{new_version}"

        mutated_prompt = (
            f"{latest_bp.system_prompt}\n\n"
            f"[SYSTEM EVOLUTION v{new_version} NOTICE]: "
            f"Prior generation achieved score {current_score:.2f}. "
            "Ensure outputs remain highly accurate, concise, and adhere strictly to compute safety constraints."
        )

        evolved_bp = AgentBlueprint(
            blueprint_id=new_blueprint_id,
            parent_id=latest_bp.blueprint_id,
            version=new_version,
            task_type=latest_bp.task_type,
            system_prompt=mutated_prompt,
            risk_tier=latest_bp.risk_tier,
            permissions=latest_bp.permissions,
            composite_score=current_score
        )
        self.save_blueprint(evolved_bp)
        return evolved_bp

    def blacklist_lineage(self, agent_id: str):
        latest_bp = self.get_latest_active_blueprint("tool_execution")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE blueprints SET is_blacklisted = 1 WHERE blueprint_id = ?", (latest_bp.blueprint_id,))
            conn.commit()
