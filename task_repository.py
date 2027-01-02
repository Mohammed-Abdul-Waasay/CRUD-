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
        # Serialize schema creation and seeding across simultaneous API startups.
        connection.execute("SELECT pg_advisory_xact_lock(1841701)")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id serial PRIMARY KEY,
                title text NOT NULL,
                done boolean NOT NULL DEFAULT false
            )
            """
        )
        first_run = connection.execute(
            "SELECT NOT is_called AND NOT EXISTS (SELECT 1 FROM tasks) AS seed FROM tasks_id_seq"
        ).fetchone()
        if first_run["seed"]:
            with connection.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO tasks (title, done) VALUES (%s, %s)",
                    [("Plan the week", False), ("Finish homework", False), ("Pack school bag", True)],
                )

def list_tasks():
    with connect() as connection:
        return connection.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def get_task(task_id: int):
    with connect() as connection:
        return connection.execute("SELECT * FROM tasks WHERE id = %s", (task_id,)).fetchone()


def create_task(title: str):
    with connect() as connection:
        return connection.execute(
            "INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING *", (title, False)
        ).fetchone()


def update_task(task_id: int, title: str | None, done: bool | None):
    with connect() as connection:
        return connection.execute(
            """
            UPDATE tasks SET title = COALESCE(%s, title), done = COALESCE(%s, done)
            WHERE id = %s RETURNING *
            """,
            (title, done, task_id),
        ).fetchone()


def delete_task(task_id: int) -> bool:
    with connect() as connection:
        result = connection.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
        return result.rowcount == 1

