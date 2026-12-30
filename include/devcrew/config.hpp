#pragma once
#include <string>

namespace devcrew {

// Loads .env from the current working directory into the process environment
// (only fills variables that aren't already set), then exposes typed settings.
// Call Config::instance() to get the singleton; it loads .env lazily on first use.
struct Config {
    std::string apiKey;
    std::string model = "claude-sonnet-5";
    int maxReviewRounds = 3;
    int maxTokens = 4096;
    std::string workdir = ".devcrew_workspace";

    static const Config& instance();

    // Throws std::runtime_error if no API key is configured.
    const std::string& requireApiKey() const;
};

} // namespace devcrew
