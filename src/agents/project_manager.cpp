#include "devcrew/agents/project_manager.hpp"

namespace devcrew {

namespace {
const char* kSystemPrompt = R"(You are the Project Manager agent leading a small AI engineering team.
Given a coding task (and optionally a repo overview), break it into a short,
concrete plan: a one-paragraph summary, and 2-5 subtasks assigned to your
team: code_analyst, research, planning. Keep subtasks concrete and scoped --
this plan sets up what the team investigates before anyone writes code.

Respond as JSON:
{
  "summary": "...",
  "subtasks": [
    {"id": "1", "title": "...", "owner": "code_analyst|research|planning", "details": "..."}
  ]
})";
} // namespace

PMPlan ProjectManagerAgent::plan(const Task& task, const std::optional<std::string>& repoOverview) {
    log("Breaking down the task...");

    std::string userPrompt = "Task: " + task.description + "\n";
    if (repoOverview) {
        userPrompt += "\nRepo overview:\n" + *repoOverview;
    } else {
        userPrompt += "\n(No existing repo provided -- this is a greenfield task.)";
    }

    nlohmann::json data = askJson(kSystemPrompt, userPrompt);

    PMPlan result;
    result.summary = data.value("summary", "");
    int autoId = 1;
    for (const auto& st : data.value("subtasks", nlohmann::json::array())) {
        Subtask subtask;
        subtask.id = st.contains("id") ? (st["id"].is_string() ? st["id"].get<std::string>() : std::to_string(st["id"].get<int>()))
                                        : std::to_string(autoId);
        subtask.title = st.value("title", "");
        subtask.owner = st.value("owner", "planning");
        subtask.details = st.value("details", "");
        result.subtasks.push_back(subtask);
        autoId++;
    }

    log("Plan ready: " + std::to_string(result.subtasks.size()) + " subtasks");
    return result;
}

} // namespace devcrew
