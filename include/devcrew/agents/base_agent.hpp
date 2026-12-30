#pragma once
#include <functional>
#include <string>

#include <nlohmann/json.hpp>

#include "devcrew/llm.hpp"

namespace devcrew {

using Logger = std::function<void(const std::string& agentName, const std::string& message)>;

// Shared plumbing for every concrete agent: a name, a reference to the LLM
// client, and a log()/askJson() helper. Concrete agents inherit from this
// AND from the relevant I*Agent interface in iagents.hpp.
class AgentBase {
public:
    AgentBase(std::string name, const LLMClient& llm, Logger logger)
        : name_(std::move(name)), llm_(llm), logger_(std::move(logger)) {}
    virtual ~AgentBase() = default;

protected:
    void log(const std::string& message) const {
        if (logger_) logger_(name_, message);
    }

    nlohmann::json askJson(const std::string& systemPrompt, const std::string& userPrompt, int maxTokens = -1) const {
        return llm_.callJson(systemPrompt, userPrompt, maxTokens);
    }

    std::string name_;
    const LLMClient& llm_;
    Logger logger_;
};

} // namespace devcrew
