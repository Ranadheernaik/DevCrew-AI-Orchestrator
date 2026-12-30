#include "devcrew/llm.hpp"
#include "devcrew/config.hpp"

#include <curl/curl.h>

#include <stdexcept>

namespace devcrew {

namespace {

size_t writeCallback(char* ptr, size_t size, size_t nmemb, void* userdata) {
    auto* buffer = static_cast<std::string*>(userdata);
    buffer->append(ptr, size * nmemb);
    return size * nmemb;
}

// Very small helper: finds "```" fenced content, optionally prefixed with "json".
std::string extractFencedBlock(const std::string& text) {
    size_t firstFenceStart = text.find("```");
    if (firstFenceStart == std::string::npos) return "";

    size_t contentStart = firstFenceStart + 3;
    // Skip an optional "json" language tag right after the fence.
    if (text.compare(contentStart, 4, "json") == 0) {
        contentStart += 4;
    }
    // Skip the newline right after the fence/tag, if present.
    if (contentStart < text.size() && (text[contentStart] == '\n' || text[contentStart] == '\r')) {
        contentStart++;
        if (contentStart < text.size() && text[contentStart] == '\n') contentStart++;
    }

    size_t fenceEnd = text.find("```", contentStart);
    if (fenceEnd == std::string::npos) return "";

    std::string blob = text.substr(contentStart, fenceEnd - contentStart);
    // trim
    size_t start = blob.find_first_not_of(" \t\r\n");
    size_t end = blob.find_last_not_of(" \t\r\n");
    if (start == std::string::npos) return "";
    return blob.substr(start, end - start + 1);
}

} // namespace

std::string extractJsonBlob(const std::string& text) {
    std::string fenced = extractFencedBlock(text);
    if (!fenced.empty()) return fenced;

    size_t start = text.find_first_not_of(" \t\r\n");
    size_t end = text.find_last_not_of(" \t\r\n");
    std::string trimmed = (start == std::string::npos) ? text : text.substr(start, end - start + 1);

    size_t braceStart = trimmed.find('{');
    size_t bracketStart = trimmed.find('[');
    size_t objStart = std::string::npos;
    if (braceStart != std::string::npos && bracketStart != std::string::npos) {
        objStart = std::min(braceStart, bracketStart);
    } else if (braceStart != std::string::npos) {
        objStart = braceStart;
    } else if (bracketStart != std::string::npos) {
        objStart = bracketStart;
    }
    if (objStart == std::string::npos) return trimmed;

    size_t braceEnd = trimmed.rfind('}');
    size_t bracketEnd = trimmed.rfind(']');
    size_t objEnd = std::string::npos;
    if (braceEnd != std::string::npos && bracketEnd != std::string::npos) {
        objEnd = std::max(braceEnd, bracketEnd);
    } else if (braceEnd != std::string::npos) {
        objEnd = braceEnd;
    } else if (bracketEnd != std::string::npos) {
        objEnd = bracketEnd;
    }
    if (objEnd == std::string::npos || objEnd < objStart) return trimmed;

    return trimmed.substr(objStart, objEnd - objStart + 1);
}

std::string LLMClient::httpPostMessages(const nlohmann::json& body) const {
    const Config& cfg = Config::instance();
    std::string apiKey = cfg.requireApiKey();

    CURL* curl = curl_easy_init();
    if (!curl) throw std::runtime_error("Failed to initialize libcurl");

    std::string requestBody = body.dump();
    std::string responseBody;

    struct curl_slist* headers = nullptr;
    headers = curl_slist_append(headers, "content-type: application/json");
    headers = curl_slist_append(headers, "anthropic-version: 2023-06-01");
    headers = curl_slist_append(headers, ("x-api-key: " + apiKey).c_str());

    curl_easy_setopt(curl, CURLOPT_URL, "https://api.anthropic.com/v1/messages");
    curl_easy_setopt(curl, CURLOPT_POST, 1L);
    curl_easy_setopt(curl, CURLOPT_POSTFIELDS, requestBody.c_str());
    curl_easy_setopt(curl, CURLOPT_POSTFIELDSIZE, (long)requestBody.size());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, writeCallback);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &responseBody);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 180L);

    CURLcode res = curl_easy_perform(curl);
    long httpStatus = 0;
    curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &httpStatus);

    curl_slist_free_all(headers);
    curl_easy_cleanup(curl);

    if (res != CURLE_OK) {
        throw std::runtime_error(std::string("HTTP request to Anthropic API failed: ") + curl_easy_strerror(res));
    }
    if (httpStatus < 200 || httpStatus >= 300) {
        throw std::runtime_error("Anthropic API returned HTTP " + std::to_string(httpStatus) + ": " + responseBody);
    }
    return responseBody;
}

std::string LLMClient::call(const std::string& system, const std::string& user, int maxTokens) const {
    const Config& cfg = Config::instance();
    nlohmann::json body = {
        {"model", cfg.model},
        {"max_tokens", maxTokens > 0 ? maxTokens : cfg.maxTokens},
        {"system", system},
        {"messages", nlohmann::json::array({{{"role", "user"}, {"content", user}}})},
    };

    std::string responseBody = httpPostMessages(body);
    nlohmann::json parsed = nlohmann::json::parse(responseBody);

    std::string text;
    if (parsed.contains("content") && parsed["content"].is_array()) {
        for (const auto& block : parsed["content"]) {
            if (block.value("type", "") == "text") {
                if (!text.empty()) text += "\n";
                text += block.value("text", "");
            }
        }
    }
    return text;
}

nlohmann::json LLMClient::callJson(const std::string& system, const std::string& user, int maxTokens,
                                    int repairAttempts) const {
    std::string jsonSystem = system +
        "\n\nIMPORTANT: Respond with ONLY a single valid JSON object. "
        "No markdown fences, no commentary before or after.";

    std::string raw = call(jsonSystem, user, maxTokens);

    std::string lastError;
    for (int attempt = 0; attempt <= repairAttempts; attempt++) {
        std::string blob = extractJsonBlob(raw);
        try {
            return nlohmann::json::parse(blob);
        } catch (const nlohmann::json::parse_error& e) {
            lastError = e.what();
            if (attempt >= repairAttempts) break;
            raw = call(
                "You output only valid JSON. Fix the JSON below so it parses as valid JSON. "
                "Preserve the original content and meaning. Respond with ONLY the corrected JSON, nothing else.",
                blob, maxTokens);
        }
    }
    throw std::runtime_error("Model did not return valid JSON after retries: " + lastError + "\nLast raw output:\n" + raw);
}

} // namespace devcrew
