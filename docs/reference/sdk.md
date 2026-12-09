# Python and TypeScript SDKs

> Target specification. Package names and signatures are provisional.

Lightweight composable SDKs with typed platform clients, instrumentation, custom evaluator registration and local/external execution adapters. Preserve idiomatic APIs for each language; Python supports sync and async, TypeScript supports async. No application-development framework or independent full evaluation engine inside SDKs.

## Core capabilities

- Environment-based client configuration (URL, project/environment, scoped credential), explicit constructor and safe configuration diagnostics.
- Trace/span context propagation, session/component association, timing, error capture, optional payload capture and source-side redaction. Feedback and external outcome submission.
- Bounded asynchronous batching, explicit overflow policy, retry/backoff, bounded flush on shutdown, dropped event counters and stable IDs. Preserve original app exception/return behavior. Passive tracing failure must not block production by default; required CI measurements fail visibly under gate policy.
- Programmatic datasets, revisions, evaluator/suite/experiment/run operations, wait/cancel and CI reporting.
- Custom evaluator functions receive canonical EvalInput and return typed EvalResult, with declared target, version, requirements and provenance. Local and registered runners execute code in developer-owned environments; the server never executes uploaded arbitrary code.
- Optional framework instrumentation adapters, isolated dependencies; reuse OTel where feasible. API supports other languages without SDKs.

## Example (illustrative only)

```python
from tessera import Tessera
client = Tessera.from_env()

@client.trace(name="refund-agent")
async def handle_refund(request):
    return await agent.run(request)
```

The SDK must not require changing the AI framework, provider, application lifecycle or production request path. Default capture policy must be explicit; do not assume decorator automatically exports arguments/results regardless of policy.

## Tests and compatibility

Transport contract fixtures, context propagation across concurrency, queue bounds, network failure/flush, disabled capture, secret redaction, duplicate delivery, evaluator schema conformance and realistic external applications. Published compatibility ranges and versioned migration guidance. SDK examples use only public APIs.

See [API](api.md), [telemetry](telemetry.md) and [trust boundaries](../security/trust-boundaries.md).
