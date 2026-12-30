# devcrew 🤖

A small team of AI agents (built on the Claude API) that takes a coding task —
optionally against a real GitHub repo — and analyzes, plans, implements,
tests, and reviews it, looping between the Coder and Reviewer until the
change is approved or a round limit is hit.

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

## Install

```bash
git clone <this project>
cd devcrew
pip install -e .
cp .env.example .env   # then put your ANTHROPIC_API_KEY in .env
```

## Use

```bash
# Greenfield task, no repo
devcrew "Write a Python function is_palindrome(s) that ignores case and spaces"

# Work against a real GitHub repo (each run gets a fresh clone in ./.devcrew_workspace/)
devcrew "Add input validation to the login form" --repo https://github.com/you/your-app

# Work against a repo you already have locally
devcrew "Fix the off-by-one in the pagination helper" --repo-path ./my-app

# Actually execute tests (default is a safe LLM dry-run reasoning pass)
devcrew "..." --repo https://github.com/you/your-app --execute --test-command "pytest -q"
```

Every run writes `devcrew_report.md` (configurable with `--report`) with the
full plan, every round of changes, test results, and reviewer verdicts. The
approved (or last-attempted) files are left on disk. Each run with `--repo`, or with no repo at all, gets its own new
folder in `.devcrew_workspace/`, and the report and console say which one.
`--repo-path` edits that folder directly. Old run folders are not cleaned up
automatically.

With `--execute`, a change is only approved if the test command succeeds.
Changes that would write outside the project, or overwrite a file the Coder
hasn't seen in full, are refused and sent back to the Coder.

Run `devcrew --help` for all flags.

## How it's put together

```
devcrew/
├── config.py        # env/config (API key, model, round limits)
├── llm.py            # thin Anthropic API wrapper + robust JSON-mode parsing
├── models.py          # dataclasses passed between agents (Task, PMPlan, CoderOutput, ...)
├── repo.py            # git clone, bounded repo->text snapshot, applying file changes
├── executor.py        # pluggable test execution: DryRunExecutor / SubprocessExecutor
├── orchestrator.py     # wires the agents into the graph above, runs the review loop
├── report.py          # renders a RunReport as markdown
├── cli.py             # `devcrew` command
└── agents/
    ├── base.py         # shared BaseAgent (system prompt + JSON call helper)
    ├── project_manager.py
    ├── code_analyst.py
    ├── research.py
    ├── planning.py
    ├── coder.py
    ├── tester.py
    └── reviewer.py
```

Each agent is a small class: a system prompt plus a method that builds a user
prompt from upstream agents' outputs, calls the model with
`llm.call_json(...)`, and parses the result into a typed dataclass from
`models.py`. This keeps every agent's contract explicit and makes it easy to
swap in a different model, add a new agent, or change the prompts without
touching the orchestration logic.

## Design choices / extension points

This ships intentionally simple in a couple of places, with the seams to grow
them later:

- **Test execution is opt-in and unsandboxed.** By default (`DryRunExecutor`)
  no code is ever actually run — the Test agent just reasons about whether
  its tests would pass. Passing `--execute` swaps in `SubprocessExecutor`,
  which runs your `--test-command` for real via `subprocess`, with no
  container isolation. For untrusted code, replace `SubprocessExecutor` with
  a Docker- or Firecracker-backed `Executor` (see `executor.py` — it's a
  one-method interface).
- **Research agent has no live web access.** It reasons from the model's own
  knowledge and flags things worth double-checking. Give it real web search
  by adding Anthropic's hosted web-search tool to the `messages.create` call
  in `llm.py` and handling the extra content blocks in the response.
- **The "fan-out" (Code Analyst / Research / Planning) currently runs
  sequentially** for simplicity and clearer log ordering. Since they're
  independent, you can parallelize them with a thread pool or `asyncio` in
  `orchestrator.py` without changing any agent code.
- **Repo snapshots are size-capped** (see `MAX_TOTAL_CHARS` in `repo.py`) to
  keep prompts affordable on large repos. For big codebases, swap this for
  embedding-based retrieval of just the relevant files.
- **JSON parsing is self-healing**: if an agent's output doesn't parse, the
  model is asked to repair its own JSON (see `llm.call_json`) before we give
  up. A reply that was cut off by the token limit is never repaired; the run
  stops with an error instead of writing half a file.

## Testing devcrew itself

```bash
pip install pytest
pytest -q
```

The test suite mocks every agent's LLM call, so it runs offline and checks
the actual logic that's easy to get subtly wrong: the review loop terminates
on first approval, feedback is threaded into the next Coder round, repo
snapshots skip binary/vendor noise, and file changes are applied/deleted
correctly on disk.

## Contributors

- [@Ranadheernaik](https://github.com/Ranadheernaik) - project owner
- Claude (Anthropic) - AI pair-programmer, initial implementation

See [AUTHORS](AUTHORS).

> The original C++17 version of this project is preserved on the `cpp-version` branch.
