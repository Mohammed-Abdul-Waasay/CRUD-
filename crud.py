from fastapi import FastAPI

app = FastAPI(title="Task API", version="1.0")


@app.get("/")
def root() -> dict[str, str | list[str]]:
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
