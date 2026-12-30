#pragma once
#include <optional>
#include <string>
#include <vector>

#include <nlohmann/json.hpp> // nlohmann::json, used to keep each agent's raw JSON around for debugging

namespace devcrew {

struct Task {
    std::string description;
    std::optional<std::string> repoUrl;
    std::optional<std::string> repoPath; // local path once cloned/prepared
};

struct Subtask {
    std::string id;
    std::string title;
    std::string owner; // which agent should handle it
    std::string details;
};

struct PMPlan {
    std::string summary;
    std::vector<Subtask> subtasks;
};

struct CodeAnalysis {
    std::string summary;
    std::vector<std::string> relevantFiles;
    std::vector<std::string> languages;
    std::vector<std::string> risks;
    nlohmann::json raw;
};

struct ResearchNotes {
    std::string summary;
    std::vector<std::string> findings;
    std::vector<std::string> references;
    nlohmann::json raw;
};

struct ImplementationPlan {
    std::string summary;
    std::vector<std::string> steps;
    std::vector<std::string> filesToTouch;
    nlohmann::json raw;
};

struct FileChange {
    std::string path;
    std::string action; // "create" | "modify" | "delete"
    std::string content;
    std::string explanation;
};

struct CoderOutput {
    std::string summary;
    std::vector<FileChange> changes;
    nlohmann::json raw;
};

struct TestFile {
    std::string path;
    std::string content;
};

struct TestResult {
    std::string summary;
    std::vector<TestFile> tests;
    bool executed = false;
    std::optional<bool> passed; // unset = not executed / unknown
    std::string output;
    nlohmann::json raw;
};

struct ReviewResult {
    bool approved = false;
    std::string summary;
    std::vector<std::string> issues;
    std::vector<std::string> suggestions;
    nlohmann::json raw;
};

struct RoundRecord {
    int round = 0;
    CoderOutput coderOutput;
    TestResult testResult;
    ReviewResult review;
};

struct RunReport {
    Task task;
    std::optional<PMPlan> pmPlan;
    std::optional<CodeAnalysis> analysis;
    std::optional<ResearchNotes> research;
    std::optional<ImplementationPlan> plan;
    std::vector<RoundRecord> rounds;
    std::optional<ReviewResult> finalReview;
    bool approved = false;
};

} // namespace devcrew
