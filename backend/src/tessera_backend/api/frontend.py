from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, frontend_dist: Path) -> None:
    index = frontend_dist / "index.html"
    assets = frontend_dist / "assets"
    if not index.is_file() or not assets.is_dir():
        raise ValueError("frontend build must contain index.html and an assets directory")

    app.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    @app.get(
        "/projects/{project_id}/environments/{environment_id}/explore", include_in_schema=False
    )
    @app.get(
        "/projects/{project_id}/environments/{environment_id}/analyze", include_in_schema=False
    )
    @app.get("/projects/{project_id}/environments/{environment_id}", include_in_schema=False)
    def workbench() -> FileResponse:
        return FileResponse(index)

    favicon = frontend_dist / "favicon.svg"
    if favicon.is_file():

        @app.get("/favicon.svg", include_in_schema=False)
        def workbench_favicon() -> FileResponse:
            return FileResponse(favicon)
