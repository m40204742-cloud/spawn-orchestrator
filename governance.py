import hashlib
import json
import re
from datetime import datetime
from typing import Dict, Any, List, Tuple
from sqlalchemy import create_engine, Column, Integer, String, Boolean, JSON, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base

SQLALCHEMY_DATABASE_URL = "sqlite:///./spawn_governed.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={
                       "check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class SystemGovernanceDB(Base):
    __tablename__ = "system_governance"
    id = Column(Integer, primary_key=True)
    kill_switch_active = Column(Boolean, default=False)


class AuditLedgerEntry(Base):
    __tablename__ = "audit_ledger"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    entity_type = Column(String)
    payload_hash = Column(String)
    previous_hash = Column(String)
    entry_data = Column(JSON)


Base.metadata.create_all(bind=engine)


class GovernanceEngine:
    """Layer 0 Hardened Governance Core"""

    HIGH_RISK_KEYWORDS = [r"transfer", r"pay", r"delete",
                          r"drop table", r"revoke", r"grant admin"]

    @staticmethod
    def append_ledger_entry(db_session, entity_type: str, data: dict) -> str:
        """Writes an un-alterable SHA-256 entry to the ledger chain."""
        last_entry = db_session.query(AuditLedgerEntry).order_by(
            AuditLedgerEntry.id.desc()).first()
        prev_hash = last_entry.payload_hash if last_entry else "GENESIS_BLOCK_00000000000000000000000000000000"

        payload_str = json.dumps({"type": entity_type, "timestamp": str(
            datetime.utcnow()), "data": data}, sort_keys=True)
        curr_hash = hashlib.sha256(
            f"{prev_hash}:{payload_str}".encode('utf-8')).hexdigest()

        entry = AuditLedgerEntry(
            entity_type=entity_type,
            previous_hash=prev_hash,
            payload_hash=curr_hash,
            entry_data=data
        )
        db_session.add(entry)
        db_session.commit()
        return curr_hash

    @classmethod
    def inspect_payload_circuit_breaker(cls, task_description: str, tool_args: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Inspects outgoing tool calls at the wire level.
        Bypasses LLM self-reporting and inspects hard intent signatures.
        """
        combined_text = f"{task_description} {json.dumps(tool_args)}".lower()
        for pattern in cls.HIGH_RISK_KEYWORDS:
            if re.search(pattern, combined_text):
                return True, f"INTERCEPTED: Action matches high-risk pattern [{pattern.upper()}]. Pre-execution gate triggered."
        return False, "PASSED: Action within normal parameters."

    @staticmethod
    def sanitize_human_approval_payload(raw_agent_output: str, payload: dict) -> dict:
        """
        Strips away persuasive prose or fake urgency, exposing raw parameters to the human approver.
        """
        return {
            "sanitized_action": payload.get("action", "UNKNOWN_ACTION"),
            "target_recipient": payload.get("recipient", "N/A"),
            "value": payload.get("amount", "N/A"),
            "raw_payload_hash": hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:16]
        }
