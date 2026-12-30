#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class ReviewerAgent : public AgentBase, public IReviewerAgent {
public:
    ReviewerAgent(const LLMClient& llm, Logger logger) : AgentBase("Code Reviewer", llm, std::move(logger)) {}

    ReviewResult review(const Task& task, const CoderOutput& coderOutput, const TestResult& testResult) override;
};

} // namespace devcrew
