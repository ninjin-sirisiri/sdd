from pathlib import Path

from sddlib import html_finish
from sddlib.html_policy import parse_digest_metadata


def embed(root: Path, companion: Path) -> None:
    """Turn a fixture that links to its CSS into the form sdd saves today."""

    page = companion.read_bytes()
    digest = parse_digest_metadata(page).digest
    css = html_finish.load_css(root.resolve())
    companion.write_bytes(html_finish.split_page(page).with_part(digest, css))
