import os
import sqlite3
from contextlib import asynccontextmanager, closing, contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from auth import router as auth_router
import task_repository

DATABASE_PATH = Path(__file__).resolve().with_name("tasks.db")


@contextmanager
def database():
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            yield connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("DATABASE_URL"):
        task_repository.initialize()
    with database() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
            )
            """
        )
        count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        # SQLite remembers assigned IDs even if every task has been deleted.
        seeded = connection.execute(
            "SELECT 1 FROM sqlite_sequence WHERE name = 'tasks'"
        ).fetchone()
        if count == 0 and seeded is None:
            connection.executemany(
                "INSERT INTO tasks (title, done) VALUES (?, ?)",
                [("Plan the week", False), ("Finish homework", False), ("Pack school bag", True)],
            )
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


def read_task(connection: sqlite3.Connection, id: int) -> Task:
    row = connection.execute(
        "SELECT id, title, done FROM tasks WHERE id = ?", (str(id),)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return Task.model_validate(dict(row))


@app.get("/", description="Describe the Task API and its main resource.")
def root() -> dict[str, str | list[str]]:
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health", description="Check that the API is running.")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks", description="List all tasks.")
def list_tasks() -> list[Task]:
    with database() as connection:
        rows = connection.execute("SELECT id, title, done FROM tasks ORDER BY id")
        return [Task.model_validate(dict(row)) for row in rows]


@app.get("/tasks/{id}", description="Get one task by ID.")
def get_task(id: int) -> Task:
    with database() as connection:
        return read_task(connection, id)


@app.post("/tasks", status_code=201, description="Create an incomplete task.")
def create_task(data: TaskCreate) -> Task:
    with database() as connection:
        result = connection.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)", (data.title, False)
        )
        return Task(id=result.lastrowid, title=data.title, done=False)


@app.put("/tasks/{id}", description="Update a task title, completion status, or both.")
def update_task(id: int, data: TaskUpdate) -> Task:
    with database() as connection:
        connection.execute(
            "UPDATE tasks SET title = COALESCE(?, title), done = COALESCE(?, done) WHERE id = ?",
            (data.title, data.done, str(id)),
        )
        return read_task(connection, id)


@app.delete("/tasks/{id}", status_code=204, description="Delete a task by ID.")
def delete_task(id: int) -> Response:
    with database() as connection:
        result = connection.execute("DELETE FROM tasks WHERE id = ?", (str(id),))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
