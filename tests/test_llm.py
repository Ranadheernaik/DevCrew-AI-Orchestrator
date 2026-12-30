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
