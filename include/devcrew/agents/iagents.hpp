#pragma once
#include <optional>
#include <string>

#include "devcrew/models.hpp"

namespace devcrew {

class IProjectManagerAgent {
public:
    virtual ~IProjectManagerAgent() = default;
    virtual PMPlan plan(const Task& task, const std::optional<std::string>& repoOverview) = 0;
};

class ICodeAnalystAgent {
public:
    virtual ~ICodeAnalystAgent() = default;
    virtual CodeAnalysis analyze(const Task& task, const std::optional<std::string>& repoSnapshotText) = 0;
};

class IResearchAgent {
public:
    virtual ~IResearchAgent() = default;
    virtual ResearchNotes research(const Task& task) = 0;
};

class IPlanningAgent {
public:
    virtual ~IPlanningAgent() = default;
    virtual ImplementationPlan plan(const Task& task, const CodeAnalysis& analysis, const ResearchNotes& research) = 0;
};

class ICoderAgent {
public:
    virtual ~ICoderAgent() = default;
    virtual CoderOutput implement(const Task& task, const ImplementationPlan& plan,
                                   const std::optional<std::string>& repoSnapshotText,
                                   const std::optional<ReviewResult>& reviewFeedback) = 0;
};

class ITestAgent {
public:
    virtual ~ITestAgent() = default;
    virtual TestResult writeAndRun(const Task& task, const CoderOutput& coderOutput,
                                    const std::optional<std::string>& workdir) = 0;
};

class IReviewerAgent {
public:
    virtual ~IReviewerAgent() = default;
    virtual ReviewResult review(const Task& task, const CoderOutput& coderOutput, const TestResult& testResult) = 0;
};

} // namespace devcrew
