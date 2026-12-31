"""Tessera tracing for HTTPX. Import once before creating model clients."""

import atexit
import hashlib
import http.client
import json
import os
import queue
import re
import socket
import ssl
import sys
import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _config() -> tuple[dict[str, Any], Path, ssl.SSLContext]:
    workspace = Path(__file__).resolve().parent
    settings = json.loads((workspace / "connection.json").read_text())
    root = Path(json.loads((workspace / ".local.json").read_text()))
    file = root / "connections" / (_digest(str(workspace)) + ".json")
    if file.is_symlink() or (os.name != "nt" and file.stat().st_mode & 0o077):
        raise ValueError("Unsafe connection")
    connection = json.loads(file.read_text())
    request = connection["request"]
    if (
        settings["version"] != 1
        or connection["workspace"] != str(workspace)
        or connection["installation"] != str(root)
        or settings["project"] != request["project_id"]
        or settings["environment"] != request["environment_id"]
        or settings["capture_content"] != request["capture_content"]
        or _digest(connection["token"]) != request["token_hash"]
        or not re.fullmatch(r"https://localhost:\d+", connection["origin"])
    ):
        raise ValueError("Invalid connection")
    return (
        connection,
        file,
        ssl.create_default_context(cafile=str(root / "local-ca.crt")),
    )


def _deliver(
    batch: dict[str, Any],
    connection: dict[str, Any],
    file: Path,
    context: ssl.SSLContext,
) -> None:
    trace_id = batch["traces"][0]["id"]
    project = connection["request"]["project_id"]
    state = "dropped"
    try:
        client = http.client.HTTPSConnection(
            "localhost",
            int(connection["origin"].split(":")[-1]),
            context=context,
            timeout=1,
        )
        try:
            # The personal runtime binds only IPv4. A second connection
            # attempt on localhost can exceed the bounded shutdown flush.
            with socket.create_connection(("127.0.0.1", client.port), timeout=1) as sock:
                client.sock = context.wrap_socket(sock, server_hostname=client.host)
            client.request(
                "POST",
                f"/api/v1/projects/{project}/evidence/ingest",
                json.dumps(batch),
                {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + connection["token"],
                },
            )
            state = "accepted" if client.getresponse().status == 200 else "rejected"
        finally:
            client.close()
    except (OSError, http.client.HTTPException):
        state = "dropped"
    if state != "accepted":
        print(f"Tessera {state} the trace. Run tessera doctor.", file=sys.stderr)
    _record_delivery(file, trace_id, state)


def _record_delivery(file: Path, trace_id: str, state: str) -> None:
    if state == "accepted":
        _write_receipt(Path(str(file) + ".accepted"), trace_id, state)
    _write_receipt(Path(str(file) + ".receipt"), trace_id, state)


def _write_receipt(receipt: Path, trace_id: str, state: str) -> None:
    temp = Path(str(receipt) + "." + str(uuid.uuid4()))
    with open(
        temp, "x", opener=lambda path, flags: os.open(path, flags, 0o600)
    ) as output:
        json.dump({"id": trace_id, "state": state}, output)
    temp.replace(receipt)


def _start_sender(
    config: tuple[dict[str, Any], Path, ssl.SSLContext],
) -> Callable[[dict[str, Any]], None]:
    pending: queue.Queue[dict[str, Any] | None] = queue.Queue(16)

    def worker() -> None:
        while (batch := pending.get()) is not None:
            try:
                _deliver(batch, *config)
            except Exception:
                print("Tessera could not record delivery status.", file=sys.stderr)

    sender = threading.Thread(target=worker, name="Tessera", daemon=True)
    sender.start()

    def flush() -> None:
        try:
            pending.put_nowait(None)
        except queue.Full:
            pass
        sender.join(timeout=1.5)

    atexit.register(flush)

    def enqueue(batch: dict[str, Any]) -> None:
        try:
            pending.put_nowait(batch)
        except queue.Full:
            try:
                _record_delivery(config[1], batch["traces"][0]["id"], "dropped")
            except OSError:
                print("Tessera could not record delivery status.", file=sys.stderr)
            print(
                "Tessera dropped a trace because the delivery queue is full.",
                file=sys.stderr,
            )

    return enqueue


def _redact(value: Any, secrets: list[str]) -> Any:
    if isinstance(value, dict):
        return {
            key: "[redacted]"
            if re.search(
                r"authorization|api[-_]?key|cookie|password|secret|token$", key, re.I
            )
            else _redact(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, secrets) for item in value]
    if isinstance(value, str):
        value = re.sub(r"(?i)\bBearer\s+[^\s,;]+", "Bearer [redacted]", value)
        value = re.sub(r"(?i)(https?://[^\s?#]+)[?#]\S+", r"\1?[redacted]", value)
        for secret in secrets:
            value = re.sub(re.escape(secret), "[redacted]", value, flags=re.IGNORECASE)
    return value


def _protect(batch: dict[str, Any], *extra: str) -> None:
    secrets = [_token, *extra]
    secrets.extend(
        os.getenv(key, "")
        for key in (
            "OPENAI_API_KEY",
            "OPENROUTER_API_KEY",
            "ANTHROPIC_API_KEY",
            "TESSERA_REDACT",
        )
    )
    patterns = sorted(filter(None, secrets), key=len, reverse=True)
    for record in batch["traces"] + batch["spans"]:
        for key in ("name", "id", "trace_id", "parent_id", "session_id"):
            if (
                isinstance(record.get(key), str)
                and _redact(record[key], patterns) != record[key]
            ):
                raise ValueError("Sensitive operation metadata")
        if "content" not in record:
            continue
        clean = _redact(record["content"], patterns)
        if clean != record["content"]:
            record["content"] = clean
            clean["redacted"] = True


def _observe(request: Any) -> Callable[[Any], None] | None:
    if _current_trace() is not None:
        return None
    if request.method != "POST" or str(request.url) not in {
        "https://api.anthropic.com/v1/messages",
        "https://api.openai.com/v1/chat/completions",
        "https://openrouter.ai/api/v1/chat/completions",
    }:
        return None
    if len(request.content) > 262144:
        return None
    body = json.loads(request.content)
    anthropic = request.url.host == "api.anthropic.com"
    if (
        body.get("stream")
        or not isinstance(body["messages"], list)
        or not all(
            isinstance(m["content"], str) and isinstance(m["role"], str)
            for m in body["messages"]
        )
    ):
        return None
    started = _now()
    trace_id = str(uuid.uuid4())

    def finish(response: Any) -> None:
        success = response is not None and response.is_success
        outcome = "succeeded" if success else "failed"
        times = {"started_at": started, "ended_at": _now()}
        trace = {"id": trace_id, "outcome": outcome, **times}
        span = {
            "id": str(uuid.uuid4()),
            "trace_id": trace_id,
            "name": "Chat completion",
            "semantic_type": "generation",
            **times,
        }
        if _capture:
            messages = [
                {"role": m["role"], "text": m["content"]} for m in body["messages"]
            ]
            if anthropic and isinstance(body.get("system"), str):
                messages.insert(0, {"role": "system", "text": body["system"]})
            question = next(
                (m["text"] for m in reversed(messages) if m["role"] == "user"), None
            )
            content = {
                "kind": "generation",
                "status": outcome,
                "model": body.get("model"),
                "messages": messages,
            }
            reply = None

            if (
                success
                and response.is_stream_consumed
                and len(response.content) <= 262144
            ):
                try:
                    result = response.json()
                except ValueError:
                    result = {}
                if not isinstance(result, dict):
                    result = {}
                if anthropic:
                    reply = "".join(
                        block["text"]
                        for block in result.get("content", [])
                        if block["type"] == "text"
                    )
                    finish_reason = result.get("stop_reason")
                else:
                    choice = (result.get("choices") or [{}])[0]
                    reply = choice.get("message", {}).get("content")
                    finish_reason = choice.get("finish_reason")
                usage = result.get("usage") or {}
                content.update(
                    output=reply,
                    finish_reason=finish_reason,
                    input_tokens=usage.get("prompt_tokens", usage.get("input_tokens")),
                    output_tokens=usage.get(
                        "completion_tokens", usage.get("output_tokens")
                    ),
                )
            trace["content"] = {"request": question, "reply": reply}
            span["content"] = content
            authorization = request.headers.get("authorization", "")
            _protect(
                {"traces": [trace], "spans": [span]},
                authorization,
                re.sub(r"^Bearer\s+", "", authorization, flags=re.IGNORECASE),
                request.headers.get("x-api-key", ""),
            )
        _enqueue({"traces": [trace], "spans": [span]})

    return finish


def _safe_observe(request: Any) -> Callable[[Any], None] | None:
    try:
        return _observe(request)
    except Exception:
        return None


def _finish(callback: Callable[[Any], None] | None, response: Any) -> None:
    if callback is not None:
        try:
            callback(response)
        except Exception:
            print("Tessera could not collect this response.", file=sys.stderr)


def _install(httpx: Any) -> None:

    sync, asynchronous = httpx.Client.send, httpx.AsyncClient.send
    if getattr(sync, "_tessera", False):
        return

    def send(client: Any, request: Any, *args: Any, **kwargs: Any) -> Any:
        callback = _safe_observe(request)
        response = None
        try:
            response = sync(client, request, *args, **kwargs)
            return response
        finally:
            _finish(callback, response)

    async def send_async(client: Any, request: Any, *args: Any, **kwargs: Any) -> Any:
        callback = _safe_observe(request)
        response = None
        try:
            response = await asynchronous(client, request, *args, **kwargs)
            return response
        finally:
            _finish(callback, response)

    send._tessera = True
    httpx.Client.send = send
    httpx.AsyncClient.send = send_async


class RequestTrace:
    """Explicit instrumentation for custom operations and unsupported frameworks."""

    def __init__(self, session_id: str | None = None) -> None:
        self.id = str(uuid.uuid4())
        self._trace = {"id": self.id, "started_at": _now(), "session_id": session_id}
        self._spans: list[dict[str, Any]] = []
        self._closed = False

    @contextmanager
    def step(
        self,
        name: str,
        kind: Literal["custom", "tool", "retrieval", "generation"] = "custom",
        *,
        parent: str | None = None,
        **input_fields: Any,
    ) -> Iterator[tuple[str, dict[str, Any]]]:
        span = {
            "id": str(uuid.uuid4()),
            "trace_id": self.id,
            "parent_id": parent,
            "name": name,
            "semantic_type": kind,
            "started_at": _now(),
        }
        self._spans.append(span)
        fields: dict[str, Any] = {}
        try:
            yield span["id"], fields
        except BaseException:
            fields["status"] = "failed"
            raise
        finally:
            span["ended_at"] = _now()
            if _capture:
                span["content"] = {
                    "status": "succeeded",
                    **input_fields,
                    **fields,
                    "kind": kind,
                }

    def send(
        self, request: str, reply: str | None = None, *, succeeded: bool = True
    ) -> None:
        if self._closed or not _ready:
            return
        self._closed = True
        self._trace.update(
            ended_at=_now(), outcome="succeeded" if succeeded else "failed"
        )
        if _capture:
            self._trace["content"] = {"request": request, "reply": reply}
        batch = {"traces": [self._trace], "spans": self._spans}
        try:
            _protect(batch)
            _enqueue(batch)
        except Exception:
            print("Tessera could not collect this request.", file=sys.stderr)


def _agent_span(span: Any) -> dict[str, Any]:
    data = span.span_data
    kind = {"function": "tool", "response": "generation"}.get(data.type, data.type)
    record = {
        "id": span.span_id,
        "trace_id": span.trace_id,
        "parent_id": span.parent_id,
        "started_at": span.started_at,
        "ended_at": span.ended_at,
        "name": data.type,
        "semantic_type": kind,
    }
    if not _capture:
        return record
    if data.type in {"agent", "function"} and isinstance(data.name, str):
        record["name"] = data.name
    content = {"status": "failed" if span.error else "succeeded"}
    if data.type == "function":
        content.update(kind="tool", tool=data.name, result=data.output)
        if data.input:
            args = json.loads(data.input)
            if isinstance(args, dict):
                content["arguments"] = args
    elif data.type == "generation":
        messages = [
            {"role": item["role"], "text": item["content"]}
            for item in data.input or []
            if isinstance(item.get("content"), str)
        ]
        usage = data.usage or {}
        content.update(
            kind="generation",
            model=data.model,
            messages=messages,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
        )
        for item in data.output or []:
            if isinstance(item.get("content"), str):
                content["output"] = item["content"]
    else:
        content["kind"] = "custom"
    record["content"] = content
    return record


def _install_agents() -> Callable[[], Any]:
    from agents import TracingProcessor, add_trace_processor, get_current_trace

    active: dict[str, dict[str, Any]] = {}
    lock = threading.Lock()

    class Processor(TracingProcessor):
        def on_trace_start(self, trace: Any) -> None:
            with lock:
                if len(active) < 32:
                    active[trace.trace_id] = {
                        "traces": [{"id": trace.trace_id, "started_at": _now()}],
                        "spans": [],
                    }

        def on_span_start(self, span: Any) -> None:
            pass

        def on_span_end(self, span: Any) -> None:
            with lock:
                batch = active.get(span.trace_id)
                if not batch:
                    return
                if len(batch["spans"]) >= 100:
                    active.pop(span.trace_id)
                    print("Tessera dropped an oversized workflow.", file=sys.stderr)
                    return
                try:
                    record = _agent_span(span)
                except Exception:
                    record = {
                        "id": span.span_id,
                        "trace_id": span.trace_id,
                        "parent_id": span.parent_id,
                        "name": "operation",
                        "started_at": span.started_at,
                        "ended_at": span.ended_at,
                    }
                batch["spans"].append(record)

        def on_trace_end(self, trace: Any) -> None:
            with lock:
                batch = active.pop(trace.trace_id, None)
            if batch:
                batch["traces"][0]["ended_at"] = _now()
                try:
                    _protect(batch)
                    _enqueue(batch)
                except Exception:
                    print("Tessera could not collect this workflow.", file=sys.stderr)

        def shutdown(self) -> None:
            pass

        def force_flush(self) -> None:
            pass

    add_trace_processor(Processor())
    return get_current_trace


def _current_trace() -> Any:
    return None


_ready = _capture = False
try:
    _settings = _config()
    _connection = _settings[0]
    _capture = _connection["request"]["capture_content"]
    _token = _connection["token"]
    _enqueue = _start_sender(_settings)
    _ready = True
    if not _connection["plan"].get("manual"):
        if _connection["plan"].get("python_agents"):
            _current_trace = _install_agents()
        try:
            import httpx

            _install(httpx)
        except ImportError:
            pass
        try:
            import httpx2

            _install(httpx2)
        except ImportError:
            pass
        Path(str(_settings[1]) + ".loaded").touch(mode=0o600)
except Exception:
    print(
        "Tessera could not load HTTPX tracing. Check the project connection and HTTPX installation.",
        file=sys.stderr,
    )
