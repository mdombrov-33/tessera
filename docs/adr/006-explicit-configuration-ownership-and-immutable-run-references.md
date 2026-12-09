# ADR 006: Explicit configuration ownership and immutable run references

**Status:** Accepted (target architecture)

Context: engineers work in Git while domain experts configure evaluations in the UI.

Alternatives include database-only or Git-only authority and implicit bidirectional synchronization.

Decision: one explicit authority per configurable resource with controlled synchronization and immutable versions referenced by runs.

Consequence: model ownership, versioning and conflict handling; protect operational data and credentials from accidental repository export. Avoid designing two conflicting authoritative copies.
