"""Safe structured operational events for the HTTP boundary."""

import logging
import sys
import time
import traceback
from collections.abc import MutableMapping
from typing import Any, cast
from uuid import UUID, uuid4

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from tessera_backend.settings import logging_settings


def redact(_logger: Any, _method: str, event: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    sensitive = {"password", "authorization", "api_key", "token", "secret", "cookie", "dsn"}

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: "[redacted]" if str(key).lower() in sensitive else clean(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [clean(item) for item in value]
        return value

    return cast(dict[str, Any], clean(event))


def make_logger(*, fallback: bool = False) -> Any:
    settings = None if fallback else logging_settings()
    level_name = settings.log_level if settings else "INFO"
    output_format = settings.log_format if settings else "json"
    levels = {"DEBUG": logging.DEBUG, "INFO": logging.INFO, "ERROR": logging.ERROR}
    if level_name not in levels or output_format not in {"json", "console"}:
        raise ValueError("invalid logging configuration")
    renderer = (
        structlog.dev.ConsoleRenderer(colors=False)
        if output_format == "console"
        else structlog.processors.JSONRenderer()
    )
    return structlog.wrap_logger(
        structlog.PrintLogger(file=sys.stderr),
        wrapper_class=structlog.make_filtering_bound_logger(levels[level_name]),
        processors=[
            structlog.contextvars.merge_contextvars,
            redact,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            renderer,
        ],
    ).bind(service="tessera-backend")


def request_id(scope: Scope) -> str:
    values = [value for name, value in scope.get("headers", []) if name.lower() == b"x-request-id"]
    if len(values) == 1:
        try:
            value = cast(bytes, values[0]).decode("ascii")
            parsed = UUID(value)
            if parsed.version == 4 and str(parsed) == value:
                return value
        except ValueError, UnicodeDecodeError:
            pass
    return str(uuid4())


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp, logger: Any) -> None:
        self.app = app
        self.logger = logger

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        identifier = request_id(scope)
        tokens = structlog.contextvars.bind_contextvars(request_id=identifier)
        start = time.monotonic()
        status = 500
        started = False
        error_fields: dict[str, Any] = {}

        async def capture(message: Message) -> None:
            nonlocal status, started
            if message["type"] == "http.response.start":
                status = message["status"]
                started = True
                headers = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ]
                message["headers"] = [*headers, (b"x-request-id", identifier.encode("ascii"))]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception as exc:
            # Exception text and source lines can contain credentials or captured content.
            error_fields = {
                "error_type": type(exc).__name__,
                "stack": [frame.name for frame in traceback.extract_tb(exc.__traceback__)],
            }
            if started:
                raise RuntimeError("request failed after response started") from None
            await capture(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await capture(
                {"type": "http.response.body", "body": b'{"detail":"Internal Server Error"}'}
            )
        finally:
            route = scope.get("route")
            path = getattr(route, "path", None) or "unmatched"
            event: MutableMapping[str, Any] = {
                "method": scope["method"]
                if scope["method"] in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
                else "OTHER",
                "route": path,
                "status": status,
                "duration_ms": round((time.monotonic() - start) * 1000, 3),
                **error_fields,
            }
            try:
                if status >= 500 or error_fields:
                    self.logger.error("request_completed", **event)
                else:
                    self.logger.info("request_completed", **event)
            finally:
                structlog.contextvars.reset_contextvars(**tokens)
