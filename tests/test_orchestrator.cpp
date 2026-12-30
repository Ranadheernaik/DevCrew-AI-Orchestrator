#include <memory>

#include "devcrew/orchestrator.hpp"
#include "test_framework.hpp"

using namespace devcrew;

namespace {

class FakePM : public IProjectManagerAgent {
public:
    PMPlan plan(const Task&, const std::optional<std::string>&) override { return PMPlan{"s", {}}; }
};

class FakeAnalyst : public ICodeAnalystAgent {
public:
    CodeAnalysis analyze(const Task&, const std::optional<std::string>&) override {
        CodeAnalysis a;
        a.summary = "s";
        return a;
    }
};

class FakeResearcher : public IResearchAgent {
public:
    ResearchNotes research(const Task&) override {
        ResearchNotes r;
        r.summary = "s";
        return r;
    }
};

class FakePlanner : public IPlanningAgent {
public:
    ImplementationPlan plan(const Task&, const CodeAnalysis&, const ResearchNotes&) override {
        ImplementationPlan p;
        p.summary = "s";
        return p;
    }
};

class FakeCoder : public ICoderAgent {
public:
    int callCount = 0;
    std::vector<std::optional<ReviewResult>> feedbackReceived;

    CoderOutput implement(const Task&, const ImplementationPlan&, const std::optional<std::string>&,
                           const std::optional<ReviewResult>& feedback) override {
        callCount++;
        feedbackReceived.push_back(feedback);
        CoderOutput out;
        out.summary = "s";
        return out;
    }
};

class FakeTester : public ITestAgent {
public:
    TestResult writeAndRun(const Task&, const CoderOutput&, const std::optional<std::string>&) override {
        TestResult t;
        t.summary = "s";
        return t;
    }
};

// A reviewer that always approves (used to test early stopping).
class AlwaysApproveReviewer : public IReviewerAgent {
public:
    int callCount = 0;
    ReviewResult review(const Task&, const CoderOutput&, const TestResult&) override {
        callCount++;
        ReviewResult r;
        r.approved = true;
        r.summary = "looks good";
        return r;
    }
};

// A reviewer that always requests changes (used to test the round limit).
class AlwaysRejectReviewer : public IReviewerAgent {
public:
    int callCount = 0;
    ReviewResult review(const Task&, const CoderOutput&, const TestResult&) override {
        callCount++;
        ReviewResult r;
        r.approved = false;
        r.summary = "nope";
        r.issues = {"bug"};
        return r;
    }
};

Logger nullLogger() {
    return [](const std::string&, const std::string&) {};
}

} // namespace

DEVCREW_TEST(orchestrator_stops_early_on_first_approval) {
    auto coder = std::make_shared<FakeCoder>();
    auto reviewer = std::make_shared<AlwaysApproveReviewer>();

    Orchestrator orch(std::make_shared<FakePM>(), std::make_shared<FakeAnalyst>(), std::make_shared<FakeResearcher>(),
                       std::make_shared<FakePlanner>(), coder, std::make_shared<FakeTester>(), reviewer,
                       /*maxRounds=*/5, nullLogger());

    RunReport report = orch.run(Task{"do a thing", std::nullopt, std::nullopt});

    ASSERT_TRUE(report.approved);
    ASSERT_EQ(report.rounds.size(), (size_t)1); // should not keep looping once approved
    ASSERT_EQ(reviewer->callCount, 1);
    ASSERT_EQ(coder->callCount, 1);
}

DEVCREW_TEST(orchestrator_gives_up_after_max_rounds) {
    auto coder = std::make_shared<FakeCoder>();
    auto reviewer = std::make_shared<AlwaysRejectReviewer>();

    Orchestrator orch(std::make_shared<FakePM>(), std::make_shared<FakeAnalyst>(), std::make_shared<FakeResearcher>(),
                       std::make_shared<FakePlanner>(), coder, std::make_shared<FakeTester>(), reviewer,
                       /*maxRounds=*/2, nullLogger());

    RunReport report = orch.run(Task{"do a thing", std::nullopt, std::nullopt});

    ASSERT_TRUE(!report.approved);
    ASSERT_EQ(report.rounds.size(), (size_t)2);
    ASSERT_EQ(reviewer->callCount, 2);
    ASSERT_EQ(coder->callCount, 2);

    // Coder should have been re-invoked with the prior round's (rejecting) feedback on round 2.
    ASSERT_TRUE(coder->feedbackReceived[0] == std::nullopt);
    ASSERT_TRUE(coder->feedbackReceived[1].has_value());
    ASSERT_TRUE(!coder->feedbackReceived[1]->approved);
}
