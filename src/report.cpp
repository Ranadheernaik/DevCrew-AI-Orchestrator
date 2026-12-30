#include "devcrew/report.hpp"

#include <sstream>

namespace devcrew {

namespace {
std::string truncate(const std::string& s, size_t n) {
    return s.size() > n ? s.substr(0, n) : s;
}
} // namespace

std::string renderMarkdown(const RunReport& report) {
    std::ostringstream out;
    const Task& t = report.task;

    out << "# devcrew Run Report\n\n";
    out << "**Task:** " << t.description << "\n\n";
    if (t.repoUrl) out << "**Repo:** " << *t.repoUrl << "\n\n";

    out << "**Final status:** " << (report.approved ? "\u2705 APPROVED" : "\u274c NOT APPROVED (max rounds reached)")
        << "\n";

    if (report.pmPlan) {
        out << "\n## Project Manager Plan\n\n" << report.pmPlan->summary << "\n\n";
        for (const auto& st : report.pmPlan->subtasks) {
            out << "- **[" << st.owner << "] " << st.title << "** -- " << st.details << "\n";
        }
    }

    if (report.analysis) {
        out << "\n## Code Analysis\n\n" << report.analysis->summary << "\n\n";
        if (!report.analysis->relevantFiles.empty()) {
            out << "Relevant files: ";
            for (size_t i = 0; i < report.analysis->relevantFiles.size(); i++) {
                if (i > 0) out << ", ";
                out << "`" << report.analysis->relevantFiles[i] << "`";
            }
            out << "\n";
        }
        if (!report.analysis->risks.empty()) {
            out << "\nRisks:\n";
            for (const auto& r : report.analysis->risks) out << "- " << r << "\n";
        }
    }

    if (report.research) {
        out << "\n## Research Notes\n\n" << report.research->summary << "\n\n";
        for (const auto& f : report.research->findings) out << "- " << f << "\n";
    }

    if (report.plan) {
        out << "\n## Implementation Plan\n\n" << report.plan->summary << "\n\n";
        for (const auto& s : report.plan->steps) out << "- " << s << "\n";
    }

    for (const auto& entry : report.rounds) {
        out << "\n## Round " << entry.round << "\n\n";
        out << "**Coder:** " << entry.coderOutput.summary << "\n\n";
        for (const auto& c : entry.coderOutput.changes) {
            out << "- `" << c.path << "` (" << c.action << ") -- " << c.explanation << "\n";
        }

        out << "\n**Tests:** " << entry.testResult.summary << "\n";
        out << "- executed: " << (entry.testResult.executed ? "true" : "false") << ", passed: "
            << (entry.testResult.passed ? (*entry.testResult.passed ? "true" : "false") : "unknown") << "\n";
        if (!entry.testResult.output.empty()) {
            out << "- notes: " << truncate(entry.testResult.output, 800) << "\n";
        }
        for (const auto& tf : entry.testResult.tests) out << "- wrote `" << tf.path << "`\n";

        out << "\n**Review verdict:** " << (entry.review.approved ? "APPROVED" : "CHANGES REQUESTED") << "\n";
        out << entry.review.summary << "\n";
        if (!entry.review.issues.empty()) {
            out << "\nIssues:\n";
            for (const auto& i : entry.review.issues) out << "- " << i << "\n";
        }
        if (!entry.review.suggestions.empty()) {
            out << "\nSuggestions:\n";
            for (const auto& s : entry.review.suggestions) out << "- " << s << "\n";
        }
    }

    return out.str();
}

} // namespace devcrew
