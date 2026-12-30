import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from devcrew import llm
from devcrew.llm import _extract_json_blob


def test_extract_plain_json():
    assert _extract_json_blob('{"a": 1}') == '{"a": 1}'


def test_extract_fenced_json():
    text = 'Sure, here you go:\n```json\n{"a": 1}\n```\nHope that helps!'
    assert _extract_json_blob(text) == '{"a": 1}'


def test_extract_json_with_chatter_around_it():
    text = 'Here is the plan:\n{"a": 1, "b": [1,2,3]}\nLet me know if you need more.'
    assert _extract_json_blob(text) == '{"a": 1, "b": [1,2,3]}'


def test_extract_json_array():
    text = 'result: [1, 2, 3] done'
    assert _extract_json_blob(text) == '[1, 2, 3]'


def _reply(text, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])


def _client(*replies):
    client = MagicMock()
    client.messages.stream.return_value.__enter__.return_value.get_final_message.side_effect = replies
    return client


def test_json_containing_code_fences_is_accepted_without_repair():
    data = {"changes": [{"path": "README.md", "content": "# Hi\n```bash\nls\n```\n"}]}
    client = _client(_reply(json.dumps(data)))
    with patch("devcrew.llm.get_client", return_value=client):
        assert llm.call_json("s", "u") == data
    assert client.messages.stream.call_count == 1


def test_fenced_json_containing_code_fences():
    blob = json.dumps({"content": "```bash\nls\n```"})
    assert _extract_json_blob(f"```json\n{blob}\n```") == blob


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_unfinished_reply_is_an_error_and_is_not_repaired(stop_reason):
    client = _client(_reply('{"content": "def f():\\n  ret', stop_reason), _reply('{"content": "def f():\\n  ret"}'))
    with patch("devcrew.llm.get_client", return_value=client), pytest.raises(llm.ModelOutputError):
        llm.call_json("s", "u")
    assert client.messages.stream.call_count == 1


def test_malformed_json_is_still_repaired():
    client = _client(_reply('{"a": 1,}'), _reply('{"a": 1}'))
    with patch("devcrew.llm.get_client", return_value=client):
        assert llm.call_json("s", "u") == {"a": 1}
