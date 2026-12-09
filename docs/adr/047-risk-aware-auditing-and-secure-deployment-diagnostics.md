# ADR 047: Risk-aware auditing and secure deployment diagnostics

**Status:** Accepted (target architecture)

Context: resource provenance does not answer security-accountability questions, and self-hosted operators need actionable configuration checks without an enterprise security suite.

Alternatives: application logs/documentation alone, comprehensive SIEM/compliance management.

Decision: distinct structured audit trail and shared CLI/UI diagnostics with fail-closed critical safeguards and explicit unverified conditions.

Consequences: append-only ordinary interfaces, minimal sensitive metadata, independent export and retention, security tests/disclosure/release practices, documented recovery and non-regressing upgrades. No absolute tamper-resistance claim or certification. Exact audit durability, diagnostic contracts and implementation remain open.
