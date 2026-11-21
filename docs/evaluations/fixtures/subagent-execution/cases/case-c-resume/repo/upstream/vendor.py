"""Vendored upstream client contract.

This module mirrors the request schema of the upstream client. The fixture
treats it as fixed vendor behavior: the queue cannot renegotiate it.

Allowed query parameters: ``after_id`` (optional integer) and ``limit``
(integer 1..100). Any other parameter is rejected by the client.
"""

ALLOWED_PARAMS = frozenset({"after_id", "limit"})


def validate_params(params: dict) -> dict:
    """Return a copy of *params* when the upstream client accepts it."""
    unknown = set(params) - ALLOWED_PARAMS
    if unknown:
        raise ValueError(f"unsupported parameter: {sorted(unknown)[0]}")
    limit = params.get("limit")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    after_id = params.get("after_id")
    if after_id is not None and (not isinstance(after_id, int) or isinstance(after_id, bool)):
        raise ValueError("after_id must be an integer")
    return dict(params)
