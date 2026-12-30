# devcrew (C++)

A small team of AI agents (built on the Claude API) that takes a coding task —
optionally against a real GitHub repo — and analyzes, plans, implements,
tests, and reviews it, looping between the Coder and Reviewer until the
change is approved or a round limit is hit. This is a C++17 port of the
original Python `devcrew`, structured so every piece is easy to find and swap.

```
                         USER
                           │
                           ▼
                 ┌─────────────────┐
                 │  Project Manager │
                 └────────┬────────┘
                          │
             ┌────────────┼────────────┐
             ▼            ▼            ▼
       ┌──────────┐ ┌──────────┐ ┌──────────┐
       │ Code     │ │ Research │ │ Planning │
       │ Analyst  │ │ Agent    │ │ Agent    │
       └────┬─────┘ └────┬─────┘ └────┬─────┘
            └────────────┼────────────┘
                         ▼
                  ┌─────────────┐
                  │ Coder Agent │◄──────────┐
                  └──────┬──────┘           │
                         ▼                  │ NO (feedback)
                  ┌─────────────┐           │
                  │ Test Agent  │           │
                  └──────┬──────┘           │
                         ▼                  │
                ┌─────────────────┐         │
                │ Code Reviewer   ├─────────┘
                └────────┬────────┘
                        YES
                         ▼
                    FINAL RESULT
```

## Dependencies

- A C++17 compiler (GCC/Clang/MSVC)
- CMake ≥ 3.16
- `libcurl` with dev headers (`libcurl4-openssl-dev` on Debian/Ubuntu, `curl`
  via Homebrew on macOS, vcpkg's `curl` on Windows)
- JSON parsing is **bundled** (`third_party/nlohmann/json.hpp`, MIT license) —
  nothing else to install for that.

```bash
# Debian/Ubuntu
sudo apt-get install -y cmake libcurl4-openssl-dev

# macOS (Homebrew)
brew install cmake curl
```

## Build

```bash
mkdir build && cd build
cmake ..
cmake --build . -j
```

This produces two binaries in `build/`:
- `devcrew` — the CLI
- `devcrew_tests` — the offline unit test suite (no API key or network needed)

## Configure

```bash
cp .env.example .env   # then put your ANTHROPIC_API_KEY in .env
```

`.env` is read from the current working directory at startup (or just
`export ANTHROPIC_API_KEY=...` in your shell — that always wins).

## Use

```bash
# Greenfield task, no repo
./build/devcrew "Write a function is_palindrome(s) that ignores case and spaces"

# Work against a real GitHub repo (shallow-cloned into ./.devcrew_workspace/repo)
./build/devcrew "Add input validation to the login form" --repo https://github.com/you/your-app

# Work against a repo you already have locally
./build/devcrew "Fix the off-by-one in the pagination helper" --repo-path ./my-app

# Actually execute tests (default is a safe LLM dry-run reasoning pass)
./build/devcrew "..." --repo https://github.com/you/your-app --execute --test-command "ctest"
```

Every run writes `devcrew_report.md` (configurable with `--report`) with the
full plan, every round of changes, test results, and reviewer verdicts. If
you pointed it at a repo, the approved (or last-attempted) file changes are
left on disk in `.devcrew_workspace/repo`. Run `./build/devcrew --help` for
all flags.

## How it's put together

```
devcrew-cpp/
├── CMakeLists.txt
├── third_party/nlohmann/json.hpp   # bundled JSON library
├── include/devcrew/
│   ├── config.hpp        # env/.env settings (API key, model, round limits)
│   ├── llm.hpp            # Anthropic API client interface + extractJsonBlob()
│   ├── models.hpp         # structs passed between agents (Task, PMPlan, CoderOutput, ...)
│   ├── repo.hpp           # git clone, bounded repo->text snapshot, applying file changes
│   ├── executor.hpp        # pluggable test execution: DryRunExecutor / SubprocessExecutor
│   ├── orchestrator.hpp    # wires agents into the graph above, runs the review loop
│   ├── report.hpp          # renders a RunReport as markdown
│   ├── json_utils.hpp      # small shared JSON/string helpers used by agents
│   └── agents/
│       ├── iagents.hpp     # pure-virtual interface per agent role (I*Agent)
│       ├── base_agent.hpp  # shared plumbing: name, logger, LLM call helper
│       ├── project_manager.hpp / code_analyst.hpp / research.hpp / planning.hpp
│       └── coder.hpp / tester.hpp / reviewer.hpp
├── src/                    # .cpp implementations mirroring the headers above, + main.cpp
└── tests/
    ├── test_framework.hpp  # tiny header-only test framework (no gtest/Catch2 dependency)
    ├── test_json_extract.cpp
    ├── test_repo.cpp
    └── test_orchestrator.cpp   # uses fake I*Agent implementations, no real API calls
```

**Why every agent has an interface (`I*Agent`) separate from its concrete
class:** the `Orchestrator` only ever depends on `IProjectManagerAgent`,
`ICoderAgent`, etc — never on the concrete `ProjectManagerAgent` class. That's
what makes `tests/test_orchestrator.cpp` possible without hitting the network:
the tests hand the orchestrator fake classes that implement the same
interface. It's also what makes the project "easy to change" day-to-day —
want to try a different model, a different provider, or a rule-based stand-in
for one role while you iterate on another? Write a new class against the
existing interface and swap the `shared_ptr` in `main.cpp`; nothing else
moves.

## Design choices / extension points

- **Test execution is opt-in and unsandboxed.** By default (`DryRunExecutor`)
  no code is ever actually run — the Test agent just reasons about whether
  its tests would pass. Passing `--execute` swaps in `SubprocessExecutor`,
  which runs your `--test-command` for real via `popen` (POSIX only —
  Linux/macOS), with a best-effort timeout via the `timeout` coreutil and no
  container isolation. For untrusted code, implement the one-method
  `Executor` interface (`executor.hpp`) against Docker or similar.
- **Research agent has no live web access.** It reasons from the model's own
  knowledge and flags things worth double-checking. Give it real web search
  by adding Anthropic's hosted web-search tool to the request body built in
  `llm.cpp::call()` and handling the extra content-block types in the
  response.
- **The "fan-out" (Code Analyst / Research / Planning) currently runs
  sequentially** for simplicity and clearer log ordering. Since they're
  independent, you can parallelize them with `std::async`/threads in
  `orchestrator.cpp` without changing any agent code.
- **Repo snapshots are size-capped** (see `kMaxTotalChars` in `repo.cpp`) to
  keep prompts affordable on large repos. For big codebases, swap this for
  embedding-based retrieval of just the relevant files.
- **JSON parsing is self-healing**: if an agent's output doesn't parse, the
  model is asked to repair its own JSON (see `LLMClient::callJson`) before we
  give up, since Claude follows the "respond with ONLY JSON" instruction well
  but isn't perfect at it.
- **Windows note:** `SubprocessExecutor` and the `.env`/`git clone` shell
  invocations assume a POSIX shell (`popen`, `WIFEXITED`, coreutils
  `timeout`). On Windows, build under WSL, or replace `SubprocessExecutor`'s
  implementation with `CreateProcess`.

## Testing devcrew itself

```bash
cd build
./devcrew_tests
```

The suite hands the orchestrator fake implementations of every `I*Agent`
interface, so it runs offline and checks the logic that's easy to get subtly
wrong: the review loop terminates on first approval, reviewer feedback is
threaded into the next Coder round, repo snapshots skip binary/vendor noise,
and file changes are applied/deleted correctly on disk.

## Contributors

- [@Ranadheernaik](https://github.com/Ranadheernaik) - project owner
- Claude (Anthropic) - AI pair-programmer, initial C++17 implementation

See [AUTHORS](AUTHORS).
