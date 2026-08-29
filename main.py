import uuid
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

from agent import agent_instance
from tasks import get_task, init_task_db, set_task

app = FastAPI(title="Spawn OS Orchestrator")


@app.on_event("startup")
def startup_event():
    init_task_db()


class TaskRequest(BaseModel):
    prompt: str


@app.get("/")
def read_root():
    return {"status": "online", "system": "Spawn OS Orchestrator"}


@app.post("/api/agent/run")
def run_task(request: TaskRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    set_task(task_id, "running")
    background_tasks.add_task(
        agent_instance.solve_task, task_id, request.prompt
    )
    return {"task_id": task_id, "status": "running"}


@app.get("/api/agent/task/{task_id}")
def get_task_status(task_id: str):
    task = get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
