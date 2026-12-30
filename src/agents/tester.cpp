#include "devcrew/agents/tester.hpp"
#include "devcrew/repo.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Test agent. Given a task and the code the Coder agent just wrote,
write focused tests for the new/changed behavior (unit tests where possible).
Pick a sensible test framework for the language (e.g. Catch2/GoogleTest for
C++, pytest for Python, jest for JS/TS). Also give a short judgment of
whether you expect the tests to pass against the given code, and why, in
case they are not actually executed.

Respond as JSON:
{
  "summary": "...",
  "tests": [{"path": "tests/test_foo.cpp", "content": "..."}],
  "expected_to_pass": true,
  "reasoning": "..."
})";

std::string previewChanges(const std::vector<FileChange>& changes) {
    std::string out;
    for (const auto& c : changes) {
        std::string content = c.content.substr(0, 4000);
        out += "### " + c.path + " (" + c.action + ")\n```\n" + content + "\n```\n\n";
    }
    return out;
}
} // namespace

TestResult TestAgent::writeAndRun(const Task& task, const CoderOutput& coderOutput,
                                   const std::optional<std::string>& workdir) {
    log("Writing tests...");

    std::string userPrompt = "Task: " + task.description + "\n\n" +
        "Coder summary: " + coderOutput.summary + "\n\n" +
        "Changed files:\n" + previewChanges(coderOutput.changes);

    nlohmann::json data = askJson(kSystemPrompt, userPrompt, 4096);

    TestResult result;
    result.summary = data.value("summary", "");
    for (const auto& t : data.value("tests", nlohmann::json::array())) {
        TestFile tf;
        tf.path = t.value("path", "");
        tf.content = t.value("content", "");
        result.tests.push_back(tf);
    }
    result.raw = data;

    if (workdir && runCommand_) {
        log("Executing: " + *runCommand_);

        std::vector<FileChange> testFileChanges;
        for (const auto& t : result.tests) {
            testFileChanges.push_back(FileChange{t.path, "modify", t.content, ""});
        }
        applyChanges(*workdir, testFileChanges);

        ExecutionResult execResult = executor_.run(*workdir, *runCommand_);
        result.executed = execResult.ran;
        result.passed = execResult.passed;
        result.output = execResult.output;
    } else {
        // Dry run: fall back to the LLM's own expectation.
        result.executed = false;
        if (data.contains("expected_to_pass") && data["expected_to_pass"].is_boolean()) {
            result.passed = data["expected_to_pass"].get<bool>();
        }
        result.output = data.value("reasoning", "");
    }

    log("Wrote " + std::to_string(result.tests.size()) + " test file(s); executed=" +
        (result.executed ? std::string("true") : std::string("false")));
    return result;
}

} // namespace devcrew
