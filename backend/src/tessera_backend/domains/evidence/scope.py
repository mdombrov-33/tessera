"""Scope of retained trace evidence within a project."""


def has_evidence_scope(environment_id: str | None, unscoped: bool) -> bool:
    """Choose one environment or explicitly select evidence of unknown origin."""
    return unscoped != (environment_id is not None)
