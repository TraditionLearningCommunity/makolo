"""Public link policy shared by owner and Discovery representations."""
from urllib.parse import urlsplit


def safe_public_http_url(raw):
    if not isinstance(raw, str) or raw != raw.strip() or any(
        char in raw for char in "\r\n\t"
    ):
        return None
    try:
        parts = urlsplit(raw)
        if (
            parts.scheme.lower() not in {"http", "https"}
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
        ):
            return None
    except ValueError:
        return None
    return raw
