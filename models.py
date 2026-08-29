from sqlalchemy import Column, Integer, String, Float, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import Base


class Agent(Base):
    __tablename__ = "agents"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    specialty = Column(String)

    # --- The Agent Genome ---
    capabilities = Column(JSON)  # List of functional capabilities
    forbidden_actions = Column(JSON, default=[])  # Guardrails
    # Specific operational constraints
    decision_rules = Column(JSON, default={})
    risk_level = Column(String, default="Low")  # Low, Medium, High, Extreme
    model_name = Column(String, default="gpt-4o-mini")  # Underlying model spec
    cost_per_task = Column(Float, default=0.05)
    cost_ceiling = Column(Float, default=10.00)  # Max budget per run

    # --- Lifecycle & Career Progression ---
    # 0: Candidate, 1: Observer, 2: Assisted, 3: Autonomous, 4: Trusted, 5: Strategic
    lifecycle_tier = Column(Integer, default=0)
    trust_score = Column(Float, default=50.0)  # Scaled 0 - 100
    total_tasks = Column(Integer, default=0)
    version = Column(Integer, default=1)  # For evolutionary mutation tracking

    permissions = Column(JSON)  # Legacy/granular permissions mapping

    tasks = relationship("TaskStep", back_populates="agent")
    proof_of_work = relationship("ProofOfWork", back_populates="agent")


class JobOutcome(Base):
    __tablename__ = "job_outcomes"

    id = Column(Integer, primary_key=True, index=True)
    objective = Column(String, index=True)
    # PENDING, EXECUTING, COMPLETED, REQUIRES_APPROVAL
    status = Column(String, default="PENDING")
    total_cost = Column(Float, default=0.0)

    tasks = relationship("TaskStep", back_populates="job")


class TaskStep(Base):
    __tablename__ = "task_steps"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("job_outcomes.id"))
    step_order = Column(Integer)
    action = Column(String)
    required_specialty = Column(String)
    assigned_agent_id = Column(Integer, ForeignKey("agents.id"))
    status = Column(String, default="PENDING")  # PENDING, COMPLETED, ESCALATED
    result = Column(String)
    cost = Column(Float, default=0.0)
    confidence_score = Column(Float, default=1.0)
    requires_human = Column(Boolean, default=False)

    job = relationship("JobOutcome", back_populates="tasks")
    agent = relationship("Agent", back_populates="tasks")
    proof_of_work = relationship(
        "ProofOfWork", back_populates="task_step", uselist=False)


class ProofOfWork(Base):
    __tablename__ = "proof_of_work"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("agents.id"))
    task_step_id = Column(Integer, ForeignKey("task_steps.id"))
    execution_time_sec = Column(Float)
    verified = Column(Boolean, default=True)
    audit_logs = Column(String)

    agent = relationship("Agent", back_populates="proof_of_work")
    task_step = relationship("TaskStep", back_populates="proof_of_work")


class DecisionRecord(Base):
    __tablename__ = "decision_records"

    id = Column(Integer, primary_key=True, index=True)
    task_step_id = Column(Integer, ForeignKey("task_steps.id"))
    decision_type = Column(String)
    context = Column(JSON)
    reasoning = Column(String)

    task = relationship("TaskStep")


class StandardOperatingProcedure(Base):
    __tablename__ = "standard_operating_procedures"

    id = Column(Integer, primary_key=True, index=True)
    trigger_condition = Column(String)
    learned_rule = Column(String)
    source_job_id = Column(Integer, ForeignKey("job_outcomes.id"))
    success_rate = Column(Float, default=1.0)
    is_active = Column(Boolean, default=True)


class OutcomeMetric(Base):
    __tablename__ = "outcome_metrics"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("job_outcomes.id"))
    business_value_generated = Column(Float, default=0.0)
    human_time_saved_minutes = Column(Integer, default=0)
    human_equivalent_cost = Column(Float, default=0.0)
