import logging
import re


_PASSWORD_RESET_PATH_RE = re.compile(
    r"(/account/(?:password-reset|password/reset)/)[^/\s?]+/[^/\s?]+",
    re.IGNORECASE,
)
_KEY_VALUE_SECRET_RE = re.compile(
    r"(?i)\b(authorization|password|passwd|token|secret|signature|cookie|sessionid)"
    r"([\"']?\s*[:=]\s*)(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s,;&}\]]+)"
)
_BEARER_RE = re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]+")
_CODE_NAME_RE = re.compile(r"[A-Za-z0-9_.<>]{1,120}")


def _redact_key_value(match):
    value = match.group(3)
    quote = value[0] if value[0] in {'"', "'"} and value[-1] == value[0] else ""
    return f"{match.group(1)}{match.group(2)}{quote}[redacted]{quote}"


def redact_sensitive_text(value: str) -> str:
    text = str(value)
    text = _PASSWORD_RESET_PATH_RE.sub(r"\1[redacted]/[redacted]", text)
    text = _BEARER_RE.sub(r"\1 [redacted]", text)
    return _KEY_VALUE_SECRET_RE.sub(_redact_key_value, text)


def _code_name(value):
    return value if isinstance(value, str) and _CODE_NAME_RE.fullmatch(value) else "<unknown>"


def _safe_exception_summary(exc_info):
    # Keep diagnostic type and code-frame coordinates, not the arbitrary error
    # value, source lines, local variables or full filesystem paths. Formatter
    # would otherwise append raw exception text after filtering the message.
    exception_type, _, traceback = exc_info
    frames = []
    while traceback is not None:
        frame = traceback.tb_frame
        frames.append(f"  {_code_name(frame.f_globals.get('__name__'))}."
                      f"{_code_name(frame.f_code.co_name)}:{traceback.tb_lineno}")
        traceback = traceback.tb_next
    summary = f"{_code_name(getattr(exception_type, '__name__', None))} (details omitted)"
    return "\n".join([summary, *frames[-32:]])


class SensitiveDataFilter(logging.Filter):
    """Best-effort text redaction plus safe diagnostic exception coordinates.

    Not a generic data-classifier: log producers must still avoid sending
    arbitrary private payloads and structured metadata to the logger.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            rendered = "Diagnostic message unavailable"
        record.msg = redact_sensitive_text(rendered)
        record.args = ()
        if record.exc_info:
            record.exc_text = _safe_exception_summary(record.exc_info)
            record.exc_info = None
            record._makolo_safe_exception_summary = True
        elif record.exc_text and not getattr(record, "_makolo_safe_exception_summary", False):
            record.exc_text = "Exception details omitted"
        if record.stack_info:
            record.stack_info = "Additional raw stack omitted"
        return True
