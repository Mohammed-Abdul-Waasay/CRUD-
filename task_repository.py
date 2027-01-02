import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv(Path(__file__).with_name(".env"))


def connect():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Set DATABASE_URL in .env before starting the API")

    options = {"host": os.environ["DATABASE_HOST"]} if os.getenv("DATABASE_HOST") else {}
    return psycopg.connect(database_url, row_factory=dict_row, connect_timeout=5, **options)


def initialize():
    with connect() as connection:
        # Serialize schema changes across simultaneous API startups.
        connection.execute("SELECT pg_advisory_xact_lock(1841701)")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id serial PRIMARY KEY,
                title text NOT NULL,
                done boolean NOT NULL DEFAULT false,
                owner_id uuid
            )
            """
        )
        # Legacy rows have no verified owner and must not be assigned automatically.
        connection.execute("ALTER TABLE tasks ADD COLUMN IF NOT EXISTS owner_id uuid")
        connection.execute("CREATE INDEX IF NOT EXISTS tasks_owner_id_idx ON tasks (owner_id, id)")

def list_tasks(owner_id: str):
    with connect() as connection:
        return connection.execute(
            "SELECT id, title, done FROM tasks WHERE owner_id = %s ORDER BY id", (owner_id,)
        ).fetchall()


def get_task(owner_id: str, task_id: int):
    with connect() as connection:
        return connection.execute(
            "SELECT id, title, done FROM tasks WHERE owner_id = %s AND id = %s",
            (owner_id, task_id),
        ).fetchone()


def create_task(owner_id: str, title: str):
    with connect() as connection:
        return connection.execute(
            "INSERT INTO tasks (owner_id, title) VALUES (%s, %s) RETURNING id, title, done",
            (owner_id, title),
        ).fetchone()


def update_task(owner_id: str, task_id: int, title: str | None, done: bool | None):
    with connect() as connection:
        return connection.execute(
            """
            UPDATE tasks SET title = COALESCE(%s, title), done = COALESCE(%s, done)
            WHERE owner_id = %s AND id = %s RETURNING id, title, done
            """,
            (title, done, owner_id, task_id),
        ).fetchone()


def delete_task(owner_id: str, task_id: int) -> bool:
    with connect() as connection:
        result = connection.execute(
            "DELETE FROM tasks WHERE owner_id = %s AND id = %s", (owner_id, task_id)
        )
        return result.rowcount == 1

