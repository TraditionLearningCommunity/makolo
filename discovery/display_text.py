"""Read-only Discovery presentation text, never a mutation of owner facts."""

import re


def _without_repeated_heading(value, title):
    value = str(value or "").strip()
    title = str(title or "").strip()
    if not title:
        return value
    if value == title:
        return ""
    if value.startswith(title):
        suffix = value[len(title):]
        # Only a clear heading boundary, never an ordinary sentence prefix.
        boundary = re.match(r"^(?:[ \t]*\r?\n+|[ \t]*[:—–][ \t]+|[ \t]+-[ \t]+|\.[ \t]+)", suffix)
        if boundary:
            return suffix[boundary.end():].strip()
    return value


def opportunity_display_text(title, summary, description):
    """Return concise and expanded text while retaining every distinct fact.

    A repeated standalone heading is already rendered as the title. Neither
    source records nor the API's exact owner description are rewritten.
    """
    summary = _without_repeated_heading(summary, title)
    description = _without_repeated_heading(description, title)
    if not summary:
        return description, description
    if not description or description == summary:
        return summary, summary
    if summary in description:
        return summary, description
    return summary, f"{summary}\n\n{description}"
