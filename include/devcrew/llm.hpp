#pragma once
#include <string>

#include <nlohmann/json.hpp>

namespace devcrew {

class LLMClient {
public:
    LLMClient() = default;

    // A single non-streaming completion call. Returns the concatenated text content.
    std::string call(const std::string& system, const std::string& user, int maxTokens = -1) const;

    // Calls the model and parses a JSON object out of its response. If parsing
    // fails, asks the model to repair its own output (cheap self-repair) before
    // giving up and throwing std::runtime_error.
    nlohmann::json callJson(const std::string& system, const std::string& user, int maxTokens = -1,
                             int repairAttempts = 2) const;

private:
    std::string httpPostMessages(const nlohmann::json& body) const;
};

// Exposed for unit testing: pulls the JSON object/array out of a model
// response, tolerating markdown fences or a little chatter before/after it.
std::string extractJsonBlob(const std::string& text);

} // namespace devcrew
