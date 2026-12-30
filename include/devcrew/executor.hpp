#pragma once
#include <optional>
#include <string>

namespace devcrew {

struct ExecutionResult {
    bool ran = false;
    std::optional<bool> passed;
    std::string output;
};

// Interface for actually running tests against a workspace.
//
// devcrew ships with DryRunExecutor by default (no sandboxing risk -- the
// TestAgent reasons about likely outcomes with the LLM instead). Swap in
// SubprocessExecutor (or write your own, e.g. a Docker-based one) when
// you're ready to actually execute code -- this is the extension point the
// project was designed around.
class Executor {
public:
    virtual ~Executor() = default;
    virtual ExecutionResult run(const std::string& workdir, const std::string& command) const = 0;
};

// Doesn't actually execute anything.
class DryRunExecutor : public Executor {
public:
    ExecutionResult run(const std::string& workdir, const std::string& command) const override;
};

// Actually runs a shell command (e.g. "ctest" or "./run_tests.sh") in the
// workspace directory via popen. Intentionally minimal (no container
// isolation, best-effort timeout via the `timeout` coreutil) -- only use it
// against code you trust.
class SubprocessExecutor : public Executor {
public:
    explicit SubprocessExecutor(int timeoutSeconds = 120) : timeoutSeconds_(timeoutSeconds) {}
    ExecutionResult run(const std::string& workdir, const std::string& command) const override;

private:
    int timeoutSeconds_;
};

} // namespace devcrew
