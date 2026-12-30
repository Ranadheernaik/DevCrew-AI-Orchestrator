from __future__ import annotations

import json
import re
from typing import Any

import anthropic

from .config import require_api_key, settings

_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=require_api_key())
    return _client


def call(
    system: str,
    user: str,
    *,
    max_tokens: int | None = None,
    model: str | None = None,
) -> str:
    """A single non-streaming completion call. Returns the text content."""
    client = get_client()
    response = client.messages.create(
        model=model or settings.model,
        max_tokens=max_tokens or settings.max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(parts).strip()


_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def _extract_json_blob(text: str) -> str:
    """Pull the JSON object/array out of a model response, tolerating markdown fences
    or a little chatter before/after the JSON."""
    fenced = _JSON_FENCE_RE.search(text)
    if fenced:
        return fenced.group(1).strip()
    text = text.strip()
    start_candidates = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not start_candidates:
        return text
    start = min(start_candidates)
    end_brace, end_bracket = text.rfind("}"), text.rfind("]")
    end = max(end_brace, end_bracket)
    if end == -1 or end < start:
        return text
    return text[start : end + 1]


def call_json(
    system: str,
    user: str,
    *,
    max_tokens: int | None = None,
    model: str | None = None,
    repair_attempts: int = 2,
) -> dict[str, Any]:
    """Call the model and parse a JSON object out of its response.

    If parsing fails, ask the model to fix its own output (cheap self-repair)
    before giving up.
    """
    json_system = (
        system
        + "\n\nIMPORTANT: Respond with ONLY a single valid JSON object. "
        "No markdown fences, no commentary before or after."
    )
    raw = call(json_system, user, max_tokens=max_tokens, model=model)

    last_error: Exception | None = None
    for attempt in range(repair_attempts + 1):
        blob = _extract_json_blob(raw)
        try:
            return json.loads(blob)
        except json.JSONDecodeError as e:
            last_error = e
            if attempt >= repair_attempts:
                break
            raw = call(
                "You output only valid JSON. Fix the JSON below so it parses "
                "with json.loads. Preserve the original content and meaning. "
                "Respond with ONLY the corrected JSON, nothing else.",
                blob,
                max_tokens=max_tokens,
                model=model,
            )
    raise ValueError(f"Model did not return valid JSON after retries: {last_error}\nLast raw output:\n{raw}")
