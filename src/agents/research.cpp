#include "devcrew/agents/research.hpp"
#include "devcrew/json_utils.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Research agent. Given a coding task, use your own knowledge to
surface background that will help the team: relevant libraries/APIs, common
pitfalls, best practices, and prior art/patterns worth following. You do not
have live web access -- rely on well-established knowledge, and flag clearly
when something should be double-checked against current docs (e.g. fast-
moving APIs, version-specific behavior).

Respond as JSON:
{
  "summary": "...",
  "findings": ["...", ...],
  "references": ["e.g. 'libcurl docs', 'C++ Core Guidelines', ...]"
})";
} // namespace

ResearchNotes ResearchAgent::research(const Task& task) {
    log("Researching relevant background...");

    nlohmann::json data = askJson(kSystemPrompt, "Task: " + task.description);

    ResearchNotes result;
    result.summary = data.value("summary", "");
    result.findings = jsonToStringVector(data.value("findings", nlohmann::json::array()));
    result.references = jsonToStringVector(data.value("references", nlohmann::json::array()));
    result.raw = data;

    log("Gathered " + std::to_string(result.findings.size()) + " findings");
    return result;
}

} // namespace devcrew
