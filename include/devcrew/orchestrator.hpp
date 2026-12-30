#pragma once
#include <memory>
#include <optional>
#include <string>

#include "devcrew/agents/base_agent.hpp" // for the Logger type
#include "devcrew/agents/iagents.hpp"
#include "devcrew/executor.hpp"
#include "devcrew/models.hpp"

namespace devcrew {

// Runs the full pipeline:
//   PM -> {Code Analyst, Research, Planning} -> Coder -> Test -> Reviewer
//     -> (loop back to Coder up to maxRounds if not approved) -> report
//
// Every dependency is injected as a shared_ptr to an interface (see
// agents/iagents.hpp), so tests can substitute fakes without touching this
// class, and swapping in a different implementation (e.g. a different LLM
// provider, or a smarter executor) never requires editing the orchestrator.
class Orchestrator {
public:
    Orchestrator(std::shared_ptr<IProjectManagerAgent> pm, std::shared_ptr<ICodeAnalystAgent> analyst,
                 std::shared_ptr<IResearchAgent> researcher, std::shared_ptr<IPlanningAgent> planner,
                 std::shared_ptr<ICoderAgent> coder, std::shared_ptr<ITestAgent> tester,
                 std::shared_ptr<IReviewerAgent> reviewer, int maxRounds, Logger onLog);

    std::optional<std::string> prepareRepo(Task& task) const;
    RunReport run(Task task) const;

private:
    std::shared_ptr<IProjectManagerAgent> pm_;
    std::shared_ptr<ICodeAnalystAgent> analyst_;
    std::shared_ptr<IResearchAgent> researcher_;
    std::shared_ptr<IPlanningAgent> planner_;
    std::shared_ptr<ICoderAgent> coder_;
    std::shared_ptr<ITestAgent> tester_;
    std::shared_ptr<IReviewerAgent> reviewer_;
    int maxRounds_;
    Logger onLog_;

    void log(const std::string& msg) const {
        if (onLog_) onLog_("Orchestrator", msg);
    }
};

} // namespace devcrew
