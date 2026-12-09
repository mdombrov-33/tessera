# ADR 046: Credential indirection and explicit execution trust

**Status:** Accepted (target architecture)

Context: provider secrets and executable evaluators cross multiple trust boundaries; local simplicity and shared security differ.

Alternatives: environment-only credentials, comprehensive vault, arbitrary code in core, mandatory heavy sandbox for all operations.

Decision: scoped references with encrypted native/env storage and optional adapters; native/declarative, model, external and custom execution classes with enforceable policies and accurate isolation claims.

Consequences: no arbitrary code in core, least privilege and destination restrictions, typed output, bounded runs, untrusted evidence treatment, secure rendering/imports and injection defenses beyond prompts. Hardened untrusted execution requires separate isolation infrastructure; exact runtime/adapter/security implementation deferred.
