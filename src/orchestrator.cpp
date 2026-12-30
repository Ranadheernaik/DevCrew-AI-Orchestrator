#include "devcrew/orchestrator.hpp"
#include "devcrew/config.hpp"
#include "devcrew/repo.hpp"

#include <filesystem>

namespace fs = std::filesystem;

namespace devcrew {

Orchestrator::Orchestrator(std::shared_ptr<IProjectManagerAgent> pm, std::shared_ptr<ICodeAnalystAgent> analyst,
                            std::shared_ptr<IResearchAgent> researcher, std::shared_ptr<IPlanningAgent> planner,
                            std::shared_ptr<ICoderAgent> coder, std::shared_ptr<ITestAgent> tester,
                            std::shared_ptr<IReviewerAgent> reviewer, int maxRounds, Logger onLog)
    : pm_(std::move(pm)), analyst_(std::move(analyst)), researcher_(std::move(researcher)),
      planner_(std::move(planner)), coder_(std::move(coder)), tester_(std::move(tester)),
      reviewer_(std::move(reviewer)), maxRounds_(maxRounds), onLog_(std::move(onLog)) {}

std::optional<std::string> Orchestrator::prepareRepo(Task& task) const {
    if (task.repoUrl) {
        std::string dest = (fs::path(Config::instance().workdir) / "repo").string();
        log("Cloning " + *task.repoUrl + " ...");
        task.repoPath = cloneRepo(*task.repoUrl, dest);
    }
    if (task.repoPath) {
        RepoSnapshot snapshot = snapshotRepo(*task.repoPath);
        return snapshot.text;
    }
    return std::nullopt;
}

RunReport Orchestrator::run(Task task) const {
    fs::create_directories(Config::instance().workdir);

    RunReport report;
    report.task = task;

    std::optional<std::string> repoSnapshotText = prepareRepo(task);
    report.task = task; // repoPath may have been filled in by prepareRepo

    // --- Fan-out stage: analyst, research, planning all inform the plan ---
    report.pmPlan = pm_->plan(task, repoSnapshotText);
    report.analysis = analyst_->analyze(task, repoSnapshotText);
    report.research = researcher_->research(task);
    report.plan = planner_->plan(task, *report.analysis, *report.research);

    // --- Coder -> Test -> Review loop ---
    std::optional<ReviewResult> reviewFeedback;
    for (int roundNum = 1; roundNum <= maxRounds_; roundNum++) {
        log("--- Round " + std::to_string(roundNum) + "/" + std::to_string(maxRounds_) + " ---");

        CoderOutput coderOutput = coder_->implement(task, *report.plan, repoSnapshotText, reviewFeedback);

        if (task.repoPath) {
            applyChanges(*task.repoPath, coderOutput.changes);
        }

        TestResult testResult = tester_->writeAndRun(task, coderOutput, task.repoPath);
        ReviewResult review = reviewer_->review(task, coderOutput, testResult);

        RoundRecord record;
        record.round = roundNum;
        record.coderOutput = coderOutput;
        record.testResult = testResult;
        record.review = review;
        report.rounds.push_back(record);

        reviewFeedback = review;

        if (review.approved) {
            report.approved = true;
            report.finalReview = review;
            return report;
        }
    }

    report.approved = false;
    report.finalReview = reviewFeedback;
    return report;
}

} // namespace devcrew
