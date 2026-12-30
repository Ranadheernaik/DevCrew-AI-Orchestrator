#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class CodeAnalystAgent : public AgentBase, public ICodeAnalystAgent {
public:
    CodeAnalystAgent(const LLMClient& llm, Logger logger) : AgentBase("Code Analyst", llm, std::move(logger)) {}

    CodeAnalysis analyze(const Task& task, const std::optional<std::string>& repoSnapshotText) override;
};

} // namespace devcrew
