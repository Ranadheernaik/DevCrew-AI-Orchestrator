#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class PlanningAgent : public AgentBase, public IPlanningAgent {
public:
    PlanningAgent(const LLMClient& llm, Logger logger) : AgentBase("Planning", llm, std::move(logger)) {}

    ImplementationPlan plan(const Task& task, const CodeAnalysis& analysis, const ResearchNotes& research) override;
};

} // namespace devcrew
