"""JSON helpers for parsing model outputs that may include prose around the JSON."""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def extract_json_object(text: str) -> str | None:
    """Extract the first balanced JSON object from arbitrary text.

    Returns the substring (still as text) or ``None`` if no balanced
    object is found. We try fenced code blocks first, then fall back to
    brace-counting on the raw text.
    """
    if not text:
        return None

    fenced = _FENCE_RE.search(text)
    if fenced:
        return fenced.group(1)

    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return None


def parse_json_lenient(text: str) -> tuple[Any | None, str | None]:
    """Parse JSON tolerantly. Returns ``(value, error)``; one of them is ``None``.

    Strategy:
    1. Direct ``json.loads``.
    2. Extract first balanced ``{...}`` block, then ``json.loads``.
    """
    if text is None:
        return None, "input was None"

    try:
        return json.loads(text), None
    except json.JSONDecodeError as e:
        first_err = str(e)

    candidate = extract_json_object(text)
    if candidate is None:
        return None, f"no JSON object found ({first_err})"

    try:
        return json.loads(candidate), None
    except json.JSONDecodeError as e:
        return None, f"invalid JSON object: {e}"
