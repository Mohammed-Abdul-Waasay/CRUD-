from fastapi import FastAPI

app = FastAPI(title="Task API", version="1.0")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Hello, server!"}
