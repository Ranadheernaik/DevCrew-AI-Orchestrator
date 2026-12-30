from __future__ import annotations

import json
from typing import Any

import anthropic

from .config import require_api_key, settings

_client: anthropic.Anthropic | None = None


class ModelOutputError(RuntimeError):
    """The model's reply was incomplete or could not be parsed."""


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
    """A single completion call. Returns the text content.

    Streams under the hood so large max_tokens values don't hit HTTP timeouts.
    Raises ModelOutputError if the reply is incomplete (cut off or refused), so
    a partial answer is never mistaken for a finished one.
    """
    client = get_client()
    limit = max_tokens or settings.max_tokens
    with client.messages.stream(
        model=model or settings.model,
        max_tokens=limit,
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        response = stream.get_final_message()

    if response.stop_reason == "max_tokens":
        raise ModelOutputError(
            f"The model's reply was cut off at the {limit}-token limit. "
            "Try a smaller task, or one that touches fewer or smaller files."
        )
    if response.stop_reason not in ("end_turn", "stop_sequence"):
        raise ModelOutputError(f"The model did not finish its reply (stop_reason={response.stop_reason}).")

    parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(parts).strip()


def _extract_json_blob(text: str) -> str:
    """Pull the JSON object/array out of a model response, tolerating markdown fences
    or a little chatter before/after the JSON.

    Decodes from the first opening bracket instead of searching for ``` fences,
    because fences are also legitimate *inside* JSON strings (e.g. a README).
    """
    text = text.strip()
    start_candidates = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not start_candidates:
        return text
    start = min(start_candidates)
    try:
        _, end = json.JSONDecoder().raw_decode(text, start)
        return text[start:end]
    except json.JSONDecodeError:
        pass
    # Not valid as it stands: return the widest candidate for the repair step.
    end = max(text.rfind("}"), text.rfind("]"))
    if end < start:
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
            data = json.loads(blob)
            if not isinstance(data, dict):
                raise ValueError(f"expected a JSON object, got {type(data).__name__}")
            return data
        except ValueError as e:  # includes json.JSONDecodeError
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
    raise ModelOutputError(f"Model did not return valid JSON after retries: {last_error}\nLast raw output:\n{raw}")
