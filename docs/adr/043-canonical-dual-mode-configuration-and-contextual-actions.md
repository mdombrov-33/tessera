# ADR 043: Canonical dual-mode configuration and contextual actions

**Status:** Accepted (target architecture)

Context: complex resources require sophisticated configuration while routine operations must remain quick and discoverable.

Alternatives: rigid wizards, raw configuration only, separate command implementations or comprehensive scripting.

Decision: progressive specialized visual/config editors over canonical schemas with reversible round trips, draft/publication rules and shared action registry across palette, toolbar, menus and shortcuts.

Consequences: retain inherited/overridden field provenance and advanced fields, validate drafts and published revisions, honor ownership and authorization at the service boundary, support contextual eligibility and accessible shortcuts, and avoid duplicating execution logic. No proprietary DSL or macro engine initially. Exact canonical schema and action contracts deferred.
