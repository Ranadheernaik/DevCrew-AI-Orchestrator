#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <unordered_map>

#include "devcrew/agents/code_analyst.hpp"
#include "devcrew/agents/coder.hpp"
#include "devcrew/agents/planning.hpp"
#include "devcrew/agents/project_manager.hpp"
#include "devcrew/agents/research.hpp"
#include "devcrew/agents/reviewer.hpp"
#include "devcrew/agents/tester.hpp"
#include "devcrew/config.hpp"
#include "devcrew/executor.hpp"
#include "devcrew/llm.hpp"
#include "devcrew/orchestrator.hpp"
#include "devcrew/report.hpp"

namespace fs = std::filesystem;
using namespace devcrew;

namespace {

void printUsage() {
    std::cout <<
        "devcrew - a team of AI agents that analyzes, plans, implements, tests, and reviews a coding task.\n\n"
        "Usage:\n"
        "  devcrew \"<task description>\" [options]\n\n"
        "Options:\n"
        "  --repo <url>            GitHub repo URL to clone and work in.\n"
        "  --repo-path <path>      Path to an already-local repo (alternative to --repo).\n"
        "  --execute               Actually run the test command (default: dry-run reasoning only).\n"
        "                          Only use this against code you trust -- it runs a real subprocess.\n"
        "  --test-command <cmd>    Command used to run tests when --execute is set (default: \"ctest\").\n"
        "  --max-rounds <n>        Max coder/review rounds (default: 3).\n"
        "  --report <path>         Where to write the markdown report (default: ./devcrew_report.md).\n"
        "  --help                  Show this message.\n";
}

// ANSI colors, mirroring the Python CLI's per-agent coloring.
std::string colorFor(const std::string& agent) {
    static const std::unordered_map<std::string, std::string> colors = {
        {"Orchestrator", "\033[90m"},   {"Project Manager", "\033[36m"}, {"Code Analyst", "\033[35m"},
        {"Research", "\033[33m"},       {"Planning", "\033[34m"},        {"Coder", "\033[32m"},
        {"Test Agent", "\033[92m"},     {"Code Reviewer", "\033[31m"},
    };
    auto it = colors.find(agent);
    return it != colors.end() ? it->second : "\033[37m";
}

Logger makeLogger() {
    return [](const std::string& agent, const std::string& message) {
        std::cout << colorFor(agent) << "[" << agent << "]\033[0m " << message << "\n";
    };
}

} // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        printUsage();
        return 1;
    }

    std::string taskDescription;
    std::optional<std::string> repoUrl, repoPath;
    bool execute = false;
    std::string testCommand = "ctest";
    int maxRounds = -1; // -1 => use Config default
    std::string reportPath = "devcrew_report.md";

    std::vector<std::string> args(argv + 1, argv + argc);
    for (size_t i = 0; i < args.size(); i++) {
        const std::string& arg = args[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= args.size()) throw std::runtime_error("Missing value for " + arg);
            return args[++i];
        };

        if (arg == "--help" || arg == "-h") {
            printUsage();
            return 0;
        } else if (arg == "--repo") {
            repoUrl = next();
        } else if (arg == "--repo-path") {
            repoPath = next();
        } else if (arg == "--execute") {
            execute = true;
        } else if (arg == "--test-command") {
            testCommand = next();
        } else if (arg == "--max-rounds") {
            maxRounds = std::stoi(next());
        } else if (arg == "--report") {
            reportPath = next();
        } else if (arg.rfind("--", 0) == 0) {
            std::cerr << "Unknown option: " << arg << "\n";
            printUsage();
            return 1;
        } else if (taskDescription.empty()) {
            taskDescription = arg;
        } else {
            std::cerr << "Unexpected extra argument: " << arg << "\n";
            return 1;
        }
    }

    if (taskDescription.empty()) {
        std::cerr << "Error: a task description is required.\n\n";
        printUsage();
        return 1;
    }

    std::cout << "\033[1m\U0001F916 devcrew --- AI agent dev team\033[0m\n\n";

    Task task{taskDescription, repoUrl, repoPath};

    std::shared_ptr<Executor> executor = execute ? std::static_pointer_cast<Executor>(std::make_shared<SubprocessExecutor>())
                                                  : std::static_pointer_cast<Executor>(std::make_shared<DryRunExecutor>());
    std::optional<std::string> runCommand = execute ? std::optional<std::string>(testCommand) : std::nullopt;

    // The LLMClient and Executor must outlive the agents/orchestrator that hold references to them.
    LLMClient llm;
    Logger logger = makeLogger();

    auto pm = std::make_shared<ProjectManagerAgent>(llm, logger);
    auto analyst = std::make_shared<CodeAnalystAgent>(llm, logger);
    auto researcher = std::make_shared<ResearchAgent>(llm, logger);
    auto planner = std::make_shared<PlanningAgent>(llm, logger);
    auto coder = std::make_shared<CoderAgent>(llm, logger);
    auto tester = std::make_shared<TestAgent>(llm, logger, *executor, runCommand);
    auto reviewer = std::make_shared<ReviewerAgent>(llm, logger);

    int roundsToUse = maxRounds > 0 ? maxRounds : Config::instance().maxReviewRounds;
    Orchestrator orchestrator(pm, analyst, researcher, planner, coder, tester, reviewer, roundsToUse, logger);

    RunReport report;
    try {
        report = orchestrator.run(task);
    } catch (const std::exception& e) {
        std::cerr << "\033[1;31mError:\033[0m " << e.what() << "\n";
        return 1;
    }

    std::string markdown = renderMarkdown(report);
    {
        std::ofstream out(reportPath, std::ios::binary | std::ios::trunc);
        out << markdown;
    }

    std::string status = report.approved ? "\033[1;32mAPPROVED\033[0m" : "\033[1;31mNOT APPROVED\033[0m";
    std::cout << "\nFinal status: " << status << "\n";
    std::cout << "Report written to: " << fs::absolute(reportPath).string() << "\n";

    return report.approved ? 0 : 2;
}
