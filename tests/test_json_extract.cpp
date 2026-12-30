#include "devcrew/llm.hpp"
#include "test_framework.hpp"

using devcrew::extractJsonBlob;

DEVCREW_TEST(extract_plain_json) {
    ASSERT_EQ(extractJsonBlob(R"({"a": 1})"), std::string(R"({"a": 1})"));
}

DEVCREW_TEST(extract_fenced_json) {
    std::string text = "Sure, here you go:\n```json\n{\"a\": 1}\n```\nHope that helps!";
    ASSERT_EQ(extractJsonBlob(text), std::string(R"({"a": 1})"));
}

DEVCREW_TEST(extract_json_with_chatter_around_it) {
    std::string text = "Here is the plan:\n{\"a\": 1, \"b\": [1,2,3]}\nLet me know if you need more.";
    ASSERT_EQ(extractJsonBlob(text), std::string(R"({"a": 1, "b": [1,2,3]})"));
}

DEVCREW_TEST(extract_json_array) {
    std::string text = "result: [1, 2, 3] done";
    ASSERT_EQ(extractJsonBlob(text), std::string("[1, 2, 3]"));
}
