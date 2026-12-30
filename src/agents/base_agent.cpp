#include "devcrew/agents/base_agent.hpp"

// AgentBase is header-only for now; this translation unit exists so the
// build system has a stable place to add shared agent behavior later
// (e.g. token usage tracking, shared retry policy) without touching every
// agent's CMake entry.
