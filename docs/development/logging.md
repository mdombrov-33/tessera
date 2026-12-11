# Backend operational logging

This guide is for contributors and coding agents adding backend logs. Operational
logs diagnose Tessera itself; they are not user evaluation traces, audit records,
metrics, or a replacement for those systems.

## Configuration and output

The HTTP application uses structlog and writes to stderr. The default is
single-line JSON at INFO level. Set `TESSERA_LOG_FORMAT=console` for readable
local output or `TESSERA_LOG_FORMAT=json` for JSON. Set `TESSERA_LOG_LEVEL` to
`DEBUG`, `INFO`, or `ERROR`; DEBUG is opt-in. Invalid values fail startup.
For the local development example, `.env.example` selects console output.
Logging values are validated by the shared backend settings module; add new
backend settings there and document their safe defaults in `.env.example`.
Application startup failures emit `startup_failed` with a safe error type.
Tessera's packaged and development Uvicorn commands disable its access log so
that the application owns the request completion event. Use `--no-access-log`
when starting Uvicorn manually; the configured application also disables that
logger for installations with older Compose files. Third-party logs are not all controlled by this
logger; review their configuration before enabling additional output.

## Adding events

- Use the application logger (`request.app.state.logger` in a request) or inject
  it into services that need it. Do not configure a second global logger or use
  `print` for operational events. Use short stable event names and structured,
  consistently typed fields; put no user content in the event name.
- Request context automatically supplies `request_id` through structlog
  contextvars. A canonical UUID4 `X-Request-ID` is accepted; invalid, repeated,
  or missing values are replaced. It is echoed in the response. Do not treat a
  client-supplied ID as authentication or a unique audit identity.
- The HTTP boundary emits `request_completed` once with method, route template,
  status, duration and request ID. It logs 5xx at ERROR and other responses at
  INFO. Unmatched paths are recorded as `unmatched`, not the requested URL. Avoid
  another log for the same failure in a handler. Use DEBUG for opt-in diagnostics
  and ERROR for failures; do not introduce application WARN events.
- Unexpected exceptions before a response starts produce a generic 500 and a
  single completion event with exception type and a stack of function names.
  Exception messages, locals, source lines and bodies are deliberately omitted:
  they may contain secrets. If streaming fails after headers are sent, a safe
  exception propagates to the ASGI server and it may also log the failure; the
  original response status cannot be replaced at that point.
- Never log passwords, tokens, cookies, authorization headers, DSNs, raw URLs
  or query strings, request/response bodies, captured evidence or arbitrary
  exception text. The logger redacts a small set of exact sensitive field names
  in dictionaries and lists as a safety net; it cannot detect secrets in arbitrary strings,
  renamed fields or third-party output. Select safe fields at the call site.
- Do not add an identity, tenant, version, or build SHA field unless it is
  genuinely available and appropriate to disclose. No user identity or build
  provenance is currently bound automatically. Do not use log contents as proof
  of user activity or feature correctness.

Add behavior-focused tests when changing logging: exercise request correlation,
status and error behavior, and ensure representative secrets do not appear in
stderr or responses. Operational metrics, distributed tracing, profiling,
alerting, log retention and release-time build provenance are separate work.
