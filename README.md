# Task API

A FastAPI to-do API with PostgreSQL storage and optional Supabase authentication.

## Run with Docker Compose

Install Docker with the Compose plugin. Copy [`.env.example`](./.env.example) to `.env` once (`cp .env.example .env`, or `Copy-Item .env.example .env` in PowerShell). If you already have a local environment file, add the new database settings without replacing your Supabase settings.

```sh
docker compose up
```

| Variable | Purpose |
| --- | --- |
| `POSTGRES_PASSWORD` | Local database password. Replace the example value outside disposable development. |
| `DATABASE_URL` | Connection string with the same password (URL-encoded if needed). Compose uses the internal `db` hostname automatically. |
| `PORT` | Host port for the API, default `8000`. |
| `SUPABASE_URL`, `SUPABASE_KEY` | Optional for task CRUD; required for the Supabase auth routes. |

The first startup creates the `tasks` table and inserts three sample tasks. The named `taskdata` volume keeps rows across `docker compose down` and `docker compose up`. Keep the volume if you want to keep your data. Existing SQLite files are untouched and are not imported automatically.

Open [Swagger UI](http://127.0.0.1:8000/docs) to try the API. If port 8000 is busy, change `PORT` in `.env` and use that port in the browser.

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

## Authentication

Set `SUPABASE_URL` to the HTTPS project URL (without `/rest/v1` or `/auth/v1`) and `SUPABASE_KEY` to the publishable or legacy anon key, never a service-role key. Restart Compose after changing these values. Git ignores `.env`.

| Method | Endpoint | Authentication |
| --- | --- | --- |
| POST | `/auth/signup` | Public; send `email` and `password` to register |
| POST | `/auth/login` | Public; send `email` and `password` to receive access and refresh tokens |
| GET | `/public/info` | Public |
| GET | `/protected/profile` | Bearer token; returns ID, email, and creation date |
| GET | `/protected/dashboard` | Bearer token; uses the same verification as profile |
| POST | `/auth/logout` | Bearer token; revokes the current session's refresh token and returns 204 |

In Swagger UI, run **POST /auth/login**, copy the `access_token`, and paste it into **Authorize** without the `Bearer` prefix. Then try **GET /protected/profile**. If Supabase email confirmation is enabled, verify your email before logging in. For the practice project only, the assignment allows disabling confirmation in your Supabase dashboard.

Supabase handles passwords and token verification. Logout revokes the refresh token; an already-issued access token can remain valid until it expires. Clear both tokens on the client after logout. The task routes are still public.

![Swagger UI showing bearer authorization and protected endpoints](swagger-auth.png)

## Example

Output from `curl -i http://127.0.0.1:8000/tasks/4` in the [Compose checkpoint run](https://github.com/Mohammed-Abdul-Waasay/CRUD-/actions/runs/53302344289), after restarting the entire stack (use `curl.exe` on Windows):

```http
HTTP/1.1 200 OK
date: Sat, 02 Jan 2027 13:14:53 GMT
server: uvicorn
content-length: 49
content-type: application/json

{"id":4,"title":"Compose checkpoint","done":true}
```

## Inspect the database

The screenshot shows the actual `psql` output from the checkpoint after `docker compose down` and `docker compose up`. The fourth row was created and updated through the API before the restart.

![PostgreSQL tables and task rows after restarting the Compose stack](postgres-screenshot.png)

As soon as the stack is healthy, list its tables and read the same rows as the API:

```sh
docker compose exec db psql -U postgres -d tasks -c "\dt" -c "SELECT * FROM tasks ORDER BY id;"
```

To run Postgres by itself for development, set `POSTGRES_PASSWORD` in your shell to match your local connection string:

```sh
docker run --name taskdb --env POSTGRES_PASSWORD --env POSTGRES_DB=tasks -p 127.0.0.1:5432:5432 -v taskdata:/var/lib/postgresql/data -d postgres:17
docker exec -it taskdb psql -U postgres -d tasks
```

