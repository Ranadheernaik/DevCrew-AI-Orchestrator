#include "devcrew/agents/reviewer.hpp"
#include "devcrew/json_utils.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Code Reviewer agent, the last gate before changes ship. Review
the Coder agent's changes and the Test agent's results critically:
correctness, edge cases, style/readability, and whether tests actually cover
the change. If tests failed or weren't run and you can't be confident the
code works, do not approve. Be specific and actionable in feedback -- the
Coder agent will use it to fix things.

Respond as JSON:
{
  "approved": true/false,
  "summary": "...",
  "issues": ["...", ...],
  "suggestions": ["...", ...]
})";

std::string previewChanges(const std::vector<FileChange>& changes) {
    std::string out;
    for (const auto& c : changes) {
        out += "### " + c.path + " (" + c.action + ")\n```\n" + c.content.substr(0, 4000) + "\n```\n\n";
    }
    return out;
}

std::string previewTests(const std::vector<TestFile>& tests) {
    std::string out;
    for (const auto& t : tests) {
        out += "### " + t.path + "\n```\n" + t.content.substr(0, 2000) + "\n```\n\n";
    }
    return out;
}

std::string boolOptToString(const std::optional<bool>& v) {
    if (!v) return "unknown";
    return *v ? "true" : "false";
}
} // namespace

ReviewResult ReviewerAgent::review(const Task& task, const CoderOutput& coderOutput, const TestResult& testResult) {
    log("Reviewing changes...");

    std::string userPrompt = "Task: " + task.description + "\n\n" +
        "Coder summary: " + coderOutput.summary + "\n" +
        "Changed files:\n" + previewChanges(coderOutput.changes) + "\n" +
        "Test summary: " + testResult.summary + "\n" +
        "Tests:\n" + previewTests(testResult.tests) + "\n" +
        "Test execution: executed=" + (testResult.executed ? "true" : "false") +
        ", passed=" + boolOptToString(testResult.passed) + "\n" +
        "Test output/reasoning: " + testResult.output + "\n";

    nlohmann::json data = askJson(kSystemPrompt, userPrompt, 2048);

    ReviewResult result;
    result.approved = data.value("approved", false);
    result.summary = data.value("summary", "");
    result.issues = jsonToStringVector(data.value("issues", nlohmann::json::array()));
    result.suggestions = jsonToStringVector(data.value("suggestions", nlohmann::json::array()));
    result.raw = data;

    log(std::string("Verdict: ") + (result.approved ? "APPROVED" : "CHANGES REQUESTED"));
    return result;
}

} // namespace devcrew
