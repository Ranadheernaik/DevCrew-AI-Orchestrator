#include "devcrew/agents/coder.hpp"
#include "devcrew/json_utils.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Coder agent. Given a task, an implementation plan, and (if
available) a snapshot of the existing repo, write the actual code changes.

Rules:
- Output COMPLETE file contents for every file you create or modify (not diffs/snippets) --
  the caller writes your "content" field directly to disk, overwriting the file.
- When modifying an existing file, base your new content on the version shown
  in the repo snapshot and preserve unrelated parts of it.
- Only touch files that are actually necessary for the task.
- Write clean, idiomatic code with brief comments where non-obvious.
- If you were given reviewer feedback from a previous round, address every
  point in it.

Respond as JSON:
{
  "summary": "...",
  "changes": [
    {"path": "src/foo.cpp", "action": "create|modify|delete", "content": "...", "explanation": "..."}
  ]
})";
} // namespace

CoderOutput CoderAgent::implement(const Task& task, const ImplementationPlan& plan,
                                   const std::optional<std::string>& repoSnapshotText,
                                   const std::optional<ReviewResult>& reviewFeedback) {
    log("Writing code...");

    std::string userPrompt = "Task: " + task.description + "\n\n" +
        "Implementation plan:\n" + plan.summary + "\n" + joinLines(plan.steps) +
        "\nFiles to touch: " + joinBracketed(plan.filesToTouch) + "\n";

    if (repoSnapshotText) {
        userPrompt += "\nExisting repo snapshot:\n" + *repoSnapshotText;
    }
    if (reviewFeedback && !reviewFeedback->approved) {
        userPrompt += "\n\nA previous version of your changes was reviewed and NOT approved. "
            "Reviewer summary: " + reviewFeedback->summary + "\n" +
            "Issues to fix: " + joinBracketed(reviewFeedback->issues) + "\n" +
            "Suggestions: " + joinBracketed(reviewFeedback->suggestions) + "\n" +
            "Produce a corrected full version of every affected file.";
    }

    nlohmann::json data = askJson(kSystemPrompt, userPrompt, 8192);

    CoderOutput result;
    result.summary = data.value("summary", "");
    for (const auto& c : data.value("changes", nlohmann::json::array())) {
        FileChange change;
        change.path = c.value("path", "");
        change.action = c.value("action", "modify");
        change.content = c.value("content", "");
        change.explanation = c.value("explanation", "");
        result.changes.push_back(change);
    }
    result.raw = data;

    log("Produced " + std::to_string(result.changes.size()) + " file change(s)");
    return result;
}

} // namespace devcrew
