"""KitchenOS API application and local development entry point."""

import uvicorn
from fastapi import FastAPI

from app.backend.endpoints import router as auth_router
from app.backend.kitchen_endpoints import router as kitchen_router

app = FastAPI(title="KitchenOS API", version="0.1.0")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(kitchen_router, prefix="/api/v1")


@app.get("/health/live", tags=["health"])
def health_live() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
