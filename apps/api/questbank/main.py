# questbank/main.py
from fastapi import FastAPI

app = FastAPI(title="QuestBank")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
