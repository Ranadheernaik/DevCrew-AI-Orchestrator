#include "devcrew/executor.hpp"

#include <array>
#include <cstdio>
#include <sys/wait.h> // WIFEXITED / WEXITSTATUS (POSIX; Linux/macOS)

namespace devcrew {

ExecutionResult DryRunExecutor::run(const std::string& /*workdir*/, const std::string& /*command*/) const {
    ExecutionResult result;
    result.ran = false;
    result.passed = std::nullopt;
    result.output = "(dry run: no command executed; pass --execute to run tests for real)";
    return result;
}

ExecutionResult SubprocessExecutor::run(const std::string& workdir, const std::string& command) const {
    ExecutionResult result;
    result.ran = true;

    // cd into the workspace, run the command with a best-effort timeout, and
    // fold stderr into stdout so we capture everything in one stream.
    std::string fullCommand = "cd " + workdir + " && timeout " + std::to_string(timeoutSeconds_) + "s " + command + " 2>&1";

    std::string output;
    FILE* pipe = popen(fullCommand.c_str(), "r");
    if (!pipe) {
        result.passed = false;
        result.output = "Failed to launch command via popen()";
        return result;
    }

    std::array<char, 4096> buffer{};
    size_t bytesRead;
    while ((bytesRead = fread(buffer.data(), 1, buffer.size(), pipe)) > 0) {
        output.append(buffer.data(), bytesRead);
    }
    int status = pclose(pipe);

    // On POSIX, WEXITSTATUS-style decoding; a raw 124 from `timeout` means it hit the deadline.
    int exitCode = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    if (exitCode == 124) {
        output += "\n[devcrew] command timed out after " + std::to_string(timeoutSeconds_) + "s";
    }

    result.passed = (exitCode == 0);

    // trim trailing whitespace for a tidier report
    size_t end = output.find_last_not_of(" \t\r\n");
    result.output = (end == std::string::npos) ? "" : output.substr(0, end + 1);
    return result;
}

} // namespace devcrew
