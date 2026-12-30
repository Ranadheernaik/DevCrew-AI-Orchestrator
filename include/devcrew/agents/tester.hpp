#pragma once
#include "devcrew/agents/base_agent.hpp"
#include "devcrew/agents/iagents.hpp"
#include "devcrew/executor.hpp"

namespace devcrew {

class TestAgent : public AgentBase, public ITestAgent {
public:
    TestAgent(const LLMClient& llm, Logger logger, const Executor& executor, std::optional<std::string> runCommand)
        : AgentBase("Test Agent", llm, std::move(logger)), executor_(executor), runCommand_(std::move(runCommand)) {}

    TestResult writeAndRun(const Task& task, const CoderOutput& coderOutput,
                            const std::optional<std::string>& workdir) override;

private:
    const Executor& executor_;
    std::optional<std::string> runCommand_;
};

} // namespace devcrew
