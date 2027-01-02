import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from auth import current_user, router as auth_router
import task_repository

@asynccontextmanager
async def lifespan(app: FastAPI):
    task_repository.initialize()
    yield


app = FastAPI(title="Task API", version="1.0", lifespan=lifespan)
app.include_router(auth_router)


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


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code, content={"error": error.detail}, headers=error.headers
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    issue = error.errors()[0]
    location = ".".join(str(part) for part in issue["loc"])
    return JSONResponse(status_code=400, content={"error": f"{location}: {issue['msg']}"})


@app.get("/", description="Describe the Task API and its main resource.")
def root() -> dict[str, str | list[str]]:
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health", description="Check that the API is running.")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks", description="List your tasks.")
def list_tasks(user=Depends(current_user)) -> list[Task]:
    return [Task.model_validate(row) for row in task_repository.list_tasks(user.id)]


@app.get("/tasks/{id}", description="Get one task by ID.")
def get_task(id: int, user=Depends(current_user)) -> Task:
    row = task_repository.get_task(user.id, id)
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return Task.model_validate(row)


@app.post("/tasks", status_code=201, description="Create an incomplete task.")
def create_task(data: TaskCreate, user=Depends(current_user)) -> Task:
    return Task.model_validate(task_repository.create_task(user.id, data.title))


@app.put("/tasks/{id}", description="Update a task title, completion status, or both.")
def update_task(id: int, data: TaskUpdate, user=Depends(current_user)) -> Task:
    row = task_repository.update_task(user.id, id, data.title, data.done)
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return Task.model_validate(row)


@app.delete("/tasks/{id}", status_code=204, description="Delete a task by ID.")
def delete_task(id: int, user=Depends(current_user)) -> Response:
    if not task_repository.delete_task(user.id, id):
        raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
