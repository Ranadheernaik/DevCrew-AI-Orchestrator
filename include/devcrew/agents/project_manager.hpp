#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"

namespace devcrew {

class ProjectManagerAgent : public AgentBase, public IProjectManagerAgent {
public:
    ProjectManagerAgent(const LLMClient& llm, Logger logger) : AgentBase("Project Manager", llm, std::move(logger)) {}

    PMPlan plan(const Task& task, const std::optional<std::string>& repoOverview) override;
};

} // namespace devcrew
