#include "devcrew/agents/code_analyst.hpp"
#include "devcrew/json_utils.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Code Analyst agent. Given a repo snapshot (file tree + contents)
and a task, identify what's relevant: which files/modules matter for this
task, what languages/frameworks are in play, and any risks or gotchas
(fragile code, missing tests, unclear ownership, etc). Be specific about file
paths you actually see in the snapshot -- don't invent files.

Respond as JSON:
{
  "summary": "...",
  "relevant_files": ["path/to/file.cpp", ...],
  "languages": ["c++", ...],
  "risks": ["...", ...]
})";
} // namespace

CodeAnalysis CodeAnalystAgent::analyze(const Task& task, const std::optional<std::string>& repoSnapshotText) {
    log("Analyzing codebase...");

    if (!repoSnapshotText) {
        CodeAnalysis result;
        result.summary = "No existing repository was provided; this is a greenfield task.";
        return result;
    }

    std::string userPrompt = "Task: " + task.description + "\n\nRepo snapshot:\n" + *repoSnapshotText;
    nlohmann::json data = askJson(kSystemPrompt, userPrompt, 2048);

    CodeAnalysis result;
    result.summary = data.value("summary", "");
    result.relevantFiles = jsonToStringVector(data.value("relevant_files", nlohmann::json::array()));
    result.languages = jsonToStringVector(data.value("languages", nlohmann::json::array()));
    result.risks = jsonToStringVector(data.value("risks", nlohmann::json::array()));
    result.raw = data;

    log("Found " + std::to_string(result.relevantFiles.size()) + " relevant files");
    return result;
}

} // namespace devcrew
