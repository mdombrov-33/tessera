# ADR 001: Shared engine with guided and specialized experiences

**Status:** Accepted (target architecture)

Context: modern AI applications combine several architectures and users have varying levels of evaluation expertise.

Alternatives include mandatory guided workflows, generic workspaces only, or independently implemented specialized modules.

Decision: a shared resource model and evaluation engine, with both guided and direct access and composable capability packs.

Consequence: specialized functionality should not introduce duplicated trace stores, incompatible datasets or mutually exclusive project types. Composition and interface contracts require later design.
