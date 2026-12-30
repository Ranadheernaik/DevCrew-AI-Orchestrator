#pragma once
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

namespace devcrew {

inline std::vector<std::string> jsonToStringVector(const nlohmann::json& arr) {
    std::vector<std::string> out;
    if (!arr.is_array()) return out;
    for (const auto& item : arr) {
        if (item.is_string()) out.push_back(item.get<std::string>());
    }
    return out;
}

// Renders a vector<string> as "[a, b, c]", used to embed lists into prompts
// the same way Python's f"{some_list}" does.
inline std::string joinBracketed(const std::vector<std::string>& items) {
    std::string out = "[";
    for (size_t i = 0; i < items.size(); i++) {
        if (i > 0) out += ", ";
        out += items[i];
    }
    out += "]";
    return out;
}

// Joins with newlines, e.g. for turning a vector of plan steps into prompt text.
inline std::string joinLines(const std::vector<std::string>& items) {
    std::string out;
    for (const auto& item : items) {
        out += item + "\n";
    }
    return out;
}

} // namespace devcrew
