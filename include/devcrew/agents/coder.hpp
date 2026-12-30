#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class CoderAgent : public AgentBase, public ICoderAgent {
public:
    CoderAgent(const LLMClient& llm, Logger logger) : AgentBase("Coder", llm, std::move(logger)) {}

    CoderOutput implement(const Task& task, const ImplementationPlan& plan,
                           const std::optional<std::string>& repoSnapshotText,
                           const std::optional<ReviewResult>& reviewFeedback) override;
};

} // namespace devcrew
