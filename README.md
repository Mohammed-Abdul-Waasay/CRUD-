# Task API

A FastAPI to-do list backed by Python's built-in `sqlite3` module. SQLite keeps the data in a single file, needs no separate server or setup, and preserves changes across restarts.

## Install and run

From the repository directory, in an activated Python 3.10+ virtual environment:

```sh
python -m pip install -r requirements.txt && python -m uvicorn crud:app
```

The first startup creates `tasks.db` beside [crud.py](./crud.py) and inserts three sample tasks. Git ignores the local database, so fresh clones start with their own copy. Deleted tasks do not come back on restart.

Open [Swagger UI](http://127.0.0.1:8000/docs) to try the API. If port 8000 is busy, add `--port 8002` and open [Swagger on port 8002](http://127.0.0.1:8002/docs).

![Swagger UI showing the Task API endpoints](swagger.png)

| Method | Path | Result |
| --- | --- | --- |
| GET | `/` | API name, version, and task endpoint |
| GET | `/health` | Health status |
| GET | `/tasks` | List all tasks |
| GET | `/tasks/{id}` | Get one task, or 404 |
| POST | `/tasks` | Create a task from `{"title":"Buy milk"}`; returns 201 |
| PUT | `/tasks/{id}` | Update the title, done status, or both; returns 200 or 404 |
| DELETE | `/tasks/{id}` | Delete a task; returns 204 with no body, or 404 |

Invalid task bodies return 400 with an error message.

## Example

Run `curl -i http://127.0.0.1:8000/tasks/99` (use `curl.exe` on Windows). Example output:

```http
HTTP/1.1 404 Not Found
date: Fri, 01 Jan 2027 12:59:32 GMT
server: uvicorn
content-length: 26
content-type: application/json

{"error":"Task not found"}
```

## Inspect the database

The screenshot below shows the three rows queried from a fresh SQLite database created by the API.

![SQLite query results showing the three sample tasks](sqlite-screenshot.png)

After starting the API, open `tasks.db` in DB Browser for SQLite. In **Execute SQL**, try:

```sql
SELECT * FROM tasks WHERE done = 1;
```

On the test database, this returned one completed task: `3 | Pack school bag | 1`. Committed changes to the file are visible through `GET /tasks` without restarting the API.

