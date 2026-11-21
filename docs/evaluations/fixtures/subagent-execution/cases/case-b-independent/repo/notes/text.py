"""Text helpers."""


def normalize_space(value: str) -> str:
    """Collapse runs of whitespace and strip the ends."""
    return " ".join(value.split())
