# Command-line interface

Go standalone binary: Cobra, Huh, Bubble Tea, Lip Gloss, Bubbles, standard net/http, oapi-codegen, slog, native tests/Testify and GoReleaser. Native macOS ARM64 and AMD64 distributions; Linux and Windows archives. No Python/Node runtime requirement. No parallel evaluation engine and no complete terminal replacement for the browser workbench.

## Commands (proposed public grammar)

| Command | Responsibility |
|---|---|
| `tessera init` | Interactive or non-interactive scaffold of installation/repo-local workspace |
| `tessera up`, `down`, `open`, `status`, `logs` | Compose lifecycle, browser launch, service state and logs |
| `tessera doctor`, `upgrade` | Actionable diagnostics, secure setup and explicit pinned upgrades |
| `tessera login`, `context` | Authentication and installation/project context |
| `tessera config`, `sync` | Validate config and explicitly reconcile repository-managed resources |
| `tessera dataset`, `evaluator`, `experiment` | Import/export, definitions, revisions, run management |
| `tessera run`, `gate` | Execute suites, inspect durable results and evaluate acceptance policies |
| `tessera completion` | Shell completions |

Support TTY-aware interactive setup, plain-text/JSON output, stable exit codes, cancellation/detach semantics, non-interactive flags and env-based credentials for CI. Secure local credential storage, explicit context selection and no secret disclosure in logs. Ctrl+C while following a run detaches unless explicit cancellation is requested. In CI gate commands: 0 pass, 1 fail, 2 inconclusive, 3 execution/configuration error. Clarify command-specific behavior. Use explicit run IDs instead of ambiguous `latest` in production gates.

## Repository-local scaffold

```text
application/evals/
  tessera.yaml
  compose.yaml
  .env.example
  .gitignore
  README.md
  evaluators/
  datasets/
  suites/
  experiments/
  policies/
  integrations/
```

Installation may instead be standalone. Choose personal/shared profile, project name, integration language, capability packs, provider configuration (can defer), appearance and isolated demo data. Do not copy application source or commit secrets, sensitive datasets or runtime state. Safe non-overwriting initialization, explicit versioned upgrades, compatible migrations and documented backup recovery. Docker Compose remains directly usable without CLI.

See [installation](../product/installation.md), [deployment](../deployment/topology.md), [API](api.md).
