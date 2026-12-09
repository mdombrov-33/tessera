from fastapi import FastAPI

from tessera_backend.api.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Tessera",
        description="Self-hosted evaluation platform",
        version="0.1.0",
    )

    app.include_router(health_router)

    return app
