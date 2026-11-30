from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.web.pages import router as pages_router

from app.api.auth import router as auth_router

app = FastAPI(
    title="Authentication System API",
    description="A RESTful API for user authentication and authorization, providing secure user registration, login, and access management.",
    version="0.1.0"
)

app.include_router(auth_router)

app.include_router(pages_router)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

@app.get("/health")
def health():
    return {"status": "OK"}