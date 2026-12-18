from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from tessera_backend.api.evidence.otlp import OTLP_PATH
from tessera_backend.api.evidence.schemas import INGEST_PATH


def register_no_cache(app: FastAPI) -> None:
    @app.middleware("http")
    async def disable_caching(request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response


def register_personal_origin(app: FastAPI) -> None:
    @app.middleware("http")
    async def protect_personal(request: Request, call_next: RequestResponseEndpoint) -> Response:
        hosts = request.headers.getlist("host")
        try:
            host = urlsplit("//" + hosts[0]) if len(hosts) == 1 else None
            client = ip_address(request.client.host) if request.client else None
            allowed = (
                host is not None
                and host.hostname in {"localhost", "127.0.0.1", "::1"}
                and host.username is None
                and host.password is None
                and host.path == ""
                and client is not None
                and client.is_loopback
            )
            origin = request.headers.get("origin")
            if origin is not None:
                expected = f"{request.url.scheme}://{hosts[0]}"
                allowed = allowed and origin == expected
        except ValueError:
            allowed = False
        if not allowed:
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        return await call_next(request)


def register_shared_origin(app: FastAPI, public_origin: str | None) -> None:
    @app.middleware("http")
    async def protect_shared(request: Request, call_next: RequestResponseEndpoint) -> Response:
        hosts = request.headers.getlist("host")
        origins = request.headers.getlist("origin")
        if (
            len(hosts) != 1
            or f"{request.url.scheme}://{hosts[0]}" != public_origin
            or len(origins) > 1
            or (origins and origins[0] != public_origin)
            or (
                request.method not in {"GET", "HEAD", "OPTIONS"}
                and origins != [public_origin]
                and not (
                    not origins and request.method == "POST" and is_ingestion_path(request.url.path)
                )
            )
        ):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        return await call_next(request)


def is_ingestion_path(path: str) -> bool:
    for template in (INGEST_PATH, OTLP_PATH):
        prefix, suffix = template.split("{project_id}")
        if path.startswith(prefix) and path.endswith(suffix):
            project = path[len(prefix) : -len(suffix)]
            if project and "/" not in project:
                return True
    return False
