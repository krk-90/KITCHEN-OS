"""KitchenOS API application and local development entry point."""

import uvicorn
from fastapi import FastAPI

from app.backend.endpoints import router as auth_router

app = FastAPI(title="KitchenOS API", version="0.1.0")
app.include_router(auth_router, prefix="/api/v1")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)