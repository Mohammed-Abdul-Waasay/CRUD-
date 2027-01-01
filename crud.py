from itertools import count
from threading import Lock

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field


app = FastAPI(title="To-Do List API")


class TodoInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1)
    completed: bool = False


class Todo(TodoInput):
    id: int


todos: dict[int, Todo] = {}
todo_ids = count(1)
todos_lock = Lock()


@app.post("/todos", status_code=status.HTTP_201_CREATED)
def create_todo(data: TodoInput) -> Todo:
    with todos_lock:
        todo = Todo(id=next(todo_ids), **data.model_dump())
        todos[todo.id] = todo
        return todo


@app.get("/todos")
def list_todos() -> list[Todo]:
    with todos_lock:
        return list(todos.values())


@app.get("/todos/{todo_id}")
def get_todo(todo_id: int) -> Todo:
    with todos_lock:
        todo = todos.get(todo_id)
        if todo is None:
            raise HTTPException(status_code=404, detail="To-do not found")
        return todo


@app.put("/todos/{todo_id}")
def update_todo(todo_id: int, data: TodoInput) -> Todo:
    with todos_lock:
        if todo_id not in todos:
            raise HTTPException(status_code=404, detail="To-do not found")
        todo = Todo(id=todo_id, **data.model_dump())
        todos[todo_id] = todo
        return todo


@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo_id: int) -> Response:
    with todos_lock:
        if todos.pop(todo_id, None) is None:
            raise HTTPException(status_code=404, detail="To-do not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
