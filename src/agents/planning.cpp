#include "devcrew/agents/planning.hpp"
#include "devcrew/json_utils.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Planning agent. Given the task, the Code Analyst's findings, and
the Research agent's notes, produce a concrete, ordered implementation plan
that a Coder agent can follow directly. Be specific about which files to
create/modify. Keep it tight -- a handful of clear steps, not a novel.

Respond as JSON:
{
  "summary": "...",
  "steps": ["1. ...", "2. ...", ...],
  "files_to_touch": ["path/to/file.cpp", ...]
})";
} // namespace

ImplementationPlan PlanningAgent::plan(const Task& task, const CodeAnalysis& analysis, const ResearchNotes& research) {
    log("Drafting implementation plan...");

    std::string userPrompt = "Task: " + task.description + "\n\n" +
        "Code Analyst summary: " + analysis.summary + "\n" +
        "Relevant files: " + joinBracketed(analysis.relevantFiles) + "\n" +
        "Risks: " + joinBracketed(analysis.risks) + "\n\n" +
        "Research summary: " + research.summary + "\n" +
        "Findings: " + joinBracketed(research.findings) + "\n";

    nlohmann::json data = askJson(kSystemPrompt, userPrompt, 2048);

    ImplementationPlan result;
    result.summary = data.value("summary", "");
    result.steps = jsonToStringVector(data.value("steps", nlohmann::json::array()));
    result.filesToTouch = jsonToStringVector(data.value("files_to_touch", nlohmann::json::array()));
    result.raw = data;

    log("Plan has " + std::to_string(result.steps.size()) + " steps touching " +
        std::to_string(result.filesToTouch.size()) + " files");
    return result;
}

} // namespace devcrew
