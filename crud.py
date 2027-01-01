from itertools import count
from threading import Lock

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

app = FastAPI(title="Task API", version="1.0")


class TaskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1)
    done: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def require_changes(self):
        changes = self.model_dump(exclude_unset=True)
        if not changes or None in changes.values():
            raise ValueError("Provide a non-empty title and/or a boolean done value")
        return self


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


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    issue = error.errors()[0]
    location = ".".join(str(part) for part in issue["loc"])
    return JSONResponse(status_code=400, content={"error": f"{location}: {issue['msg']}"})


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


@app.post("/tasks", status_code=201)
def create_task(data: TaskCreate) -> Task:
    with task_lock:
        task = Task(id=next(task_ids), title=data.title, done=False)
        tasks.append(task)
        return task


@app.put("/tasks/{id}")
def update_task(id: int, data: TaskUpdate) -> Task:
    with task_lock:
        index = find_task_index(id)
        tasks[index] = tasks[index].model_copy(update=data.model_dump(exclude_unset=True))
        return tasks[index]


@app.delete("/tasks/{id}", status_code=204)
def delete_task(id: int) -> Response:
    with task_lock:
        del tasks[find_task_index(id)]
    return Response(status_code=204)
