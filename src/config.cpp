#include "devcrew/config.hpp"

#include <cstdlib>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace devcrew {

namespace {

std::string trim(const std::string& s) {
    size_t start = s.find_first_not_of(" \t\r\n");
    if (start == std::string::npos) return "";
    size_t end = s.find_last_not_of(" \t\r\n");
    return s.substr(start, end - start + 1);
}

std::string stripQuotes(std::string s) {
    if (s.size() >= 2 && ((s.front() == '"' && s.back() == '"') || (s.front() == '\'' && s.back() == '\''))) {
        return s.substr(1, s.size() - 2);
    }
    return s;
}

void loadDotEnvIfPresent() {
    std::ifstream file(".env");
    if (!file.is_open()) return;

    std::string line;
    while (std::getline(file, line)) {
        std::string trimmed = trim(line);
        if (trimmed.empty() || trimmed[0] == '#') continue;
        size_t eq = trimmed.find('=');
        if (eq == std::string::npos) continue;

        std::string key = trim(trimmed.substr(0, eq));
        std::string value = stripQuotes(trim(trimmed.substr(eq + 1)));

        // Mimic os.environ.setdefault: don't override a value already set in the shell.
        if (std::getenv(key.c_str()) == nullptr) {
#if defined(_WIN32)
            _putenv_s(key.c_str(), value.c_str());
#else
            setenv(key.c_str(), value.c_str(), 0);
#endif
        }
    }
}

std::string getEnvOr(const char* name, const std::string& fallback) {
    const char* v = std::getenv(name);
    return v ? std::string(v) : fallback;
}

int getEnvIntOr(const char* name, int fallback) {
    const char* v = std::getenv(name);
    if (!v) return fallback;
    try {
        return std::stoi(v);
    } catch (...) {
        return fallback;
    }
}

} // namespace

const Config& Config::instance() {
    static Config cfg = [] {
        loadDotEnvIfPresent();
        Config c;
        c.apiKey = getEnvOr("ANTHROPIC_API_KEY", "");
        c.model = getEnvOr("DEVCREW_MODEL", "claude-sonnet-5");
        c.maxReviewRounds = getEnvIntOr("DEVCREW_MAX_REVIEW_ROUNDS", 3);
        c.maxTokens = getEnvIntOr("DEVCREW_MAX_TOKENS", 4096);
        c.workdir = getEnvOr("DEVCREW_WORKDIR", ".devcrew_workspace");
        return c;
    }();
    return cfg;
}

const std::string& Config::requireApiKey() const {
    if (apiKey.empty()) {
        throw std::runtime_error(
            "ANTHROPIC_API_KEY is not set. Export it, or put it in a .env file (see .env.example).");
    }
    return apiKey;
}

} // namespace devcrew
