"""Plain-text report rendering."""


def heading(title: str) -> str:
    """Render a title as a single underlined heading line."""
    title = title.strip()
    return f"{title}\n{'=' * len(title)}"
