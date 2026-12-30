#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class ResearchAgent : public AgentBase, public IResearchAgent {
public:
    ResearchAgent(const LLMClient& llm, Logger logger) : AgentBase("Research", llm, std::move(logger)) {}

    ResearchNotes research(const Task& task) override;
};

} // namespace devcrew
