"""Shared shape checks for external values in EOC contracts."""


def require_shape(valid: bool, reason: str) -> None:
    """Preserve ValueError for malformed data so callers can distinguish it from Python call errors."""
    if not valid:
        raise ValueError(reason)
