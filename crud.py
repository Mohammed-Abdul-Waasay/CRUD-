from itertools import count
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="Task API", version="1.0")


class Task(BaseModel):
    id: int
    title: str
    done: bool


tasks = [
    Task(id=1, title="Plan the week", done=False),
    Task(id=2, title="Finish homework", done=False),
    Task(id=3, title="Pack school bag", done=True),
]
task_ids = count(4)
task_lock = Lock()


class TaskNotFound(Exception):
    def __init__(self, task_id: int):
        super().__init__(f"Task {task_id} not found")


@app.exception_handler(TaskNotFound)
async def task_not_found(request: Request, error: TaskNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": str(error)})


def find_task_index(id: int) -> int:
    for index, task in enumerate(tasks):
        if task.id == id:
            return index
    raise TaskNotFound(id)


@app.get("/")
def root() -> dict[str, str | list[str]]:
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks")
def list_tasks() -> list[Task]:
    with task_lock:
        return tasks.copy()


@app.get("/tasks/{id}")
def get_task(id: int) -> Task:
    with task_lock:
        return tasks[find_task_index(id)]
