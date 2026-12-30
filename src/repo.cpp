#include "devcrew/repo.hpp"

#include <algorithm>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>

namespace fs = std::filesystem;

namespace devcrew {

namespace {

// Directories/extensions we skip when building a text snapshot of a repo, to
// keep prompts small and avoid binary noise.
const std::set<std::string> kSkipDirs = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build",
    ".mypy_cache", ".pytest_cache", ".idea", ".vscode", "cmake-build-debug", "cmake-build-release",
};
const std::set<std::string> kSkipExts = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".lock",
    ".woff", ".woff2", ".ttf", ".mp4", ".mp3", ".bin", ".exe", ".so", ".dll", ".o", ".a",
};
constexpr size_t kMaxFileChars = 20000;   // per-file cap when snapshotting
constexpr size_t kMaxTotalChars = 120000; // overall snapshot cap

bool isSkippedDir(const fs::path& p) {
    std::string name = p.filename().string();
    if (kSkipDirs.count(name)) return true;
    return !name.empty() && name[0] == '.' && name != "." && name != "..";
}

std::string runCommandCaptureStderr(const std::string& command) {
    std::string fullCommand = command + " 2>&1";
    std::string output;
    FILE* pipe = popen(fullCommand.c_str(), "r");
    if (!pipe) return "(failed to launch command)";
    char buffer[4096];
    size_t n;
    while ((n = fread(buffer, 1, sizeof(buffer), pipe)) > 0) output.append(buffer, n);
    pclose(pipe);
    return output;
}

} // namespace

std::string cloneRepo(const std::string& repoUrl, const std::string& destDir) {
    fs::path dest(destDir);
    if (fs::exists(dest)) return destDir;

    if (dest.has_parent_path()) {
        fs::create_directories(dest.parent_path());
    }

    std::string cmd = "git clone --depth 1 " + repoUrl + " " + destDir;
    std::string output = runCommandCaptureStderr(cmd);

    if (!fs::exists(dest) || fs::is_empty(dest)) {
        throw std::runtime_error("git clone failed: " + output);
    }
    return destDir;
}

RepoSnapshot snapshotRepo(const std::string& root) {
    RepoSnapshot snapshot;
    snapshot.root = root;

    std::vector<std::string> chunks;
    size_t total = 0;

    // Walk manually (rather than recursive_directory_iterator's built-in
    // recursion) so we can prune skipped directories instead of just
    // filtering after the fact.
    std::vector<fs::path> stack = {fs::path(root)};
    while (!stack.empty()) {
        fs::path dir = stack.back();
        stack.pop_back();

        std::error_code ec;
        for (const auto& entry : fs::directory_iterator(dir, ec)) {
            if (entry.is_directory()) {
                if (!isSkippedDir(entry.path())) {
                    stack.push_back(entry.path());
                }
                continue;
            }
            if (!entry.is_regular_file()) continue;

            std::string rel = fs::relative(entry.path(), root).string();
            snapshot.fileList.push_back(rel);
        }
    }
    std::sort(snapshot.fileList.begin(), snapshot.fileList.end());

    for (const auto& rel : snapshot.fileList) {
        if (total >= kMaxTotalChars) break;

        fs::path full = fs::path(root) / rel;
        std::string ext = full.extension().string();
        std::transform(ext.begin(), ext.end(), ext.begin(), ::tolower);
        if (kSkipExts.count(ext)) continue;

        std::ifstream file(full, std::ios::binary);
        if (!file.is_open()) continue;
        std::ostringstream ss;
        ss << file.rdbuf();
        std::string content = ss.str();
        if (content.size() > kMaxFileChars) content.resize(kMaxFileChars);

        std::string chunk = "### " + rel + "\n```\n" + content + "\n```\n";
        chunks.push_back(chunk);
        total += chunk.size();
    }

    std::ostringstream header;
    header << "Repo root: " << root << "\nTotal files: " << snapshot.fileList.size() << "\n\nFile tree:\n";
    size_t shown = 0;
    for (const auto& f : snapshot.fileList) {
        if (shown++ >= 500) break;
        header << f << "\n";
    }

    std::ostringstream body;
    body << header.str() << "\n";
    for (const auto& c : chunks) body << c;
    snapshot.text = body.str();

    return snapshot;
}

std::vector<std::string> applyChanges(const std::string& root, const std::vector<FileChange>& changes) {
    std::vector<std::string> touched;
    for (const auto& change : changes) {
        fs::path full = fs::path(root) / change.path;

        if (change.action == "delete") {
            std::error_code ec;
            fs::remove(full, ec);
            touched.push_back(change.path);
            continue;
        }

        if (full.has_parent_path()) {
            fs::create_directories(full.parent_path());
        }
        std::ofstream out(full, std::ios::binary | std::ios::trunc);
        out << change.content;
        touched.push_back(change.path);
    }
    return touched;
}

} // namespace devcrew
