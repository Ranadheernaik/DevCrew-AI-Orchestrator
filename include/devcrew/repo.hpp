#pragma once
#include <string>
#include <vector>

#include "devcrew/models.hpp"

namespace devcrew {

struct RepoSnapshot {
    std::string root;
    std::vector<std::string> fileList;
    std::string text; // concatenated, size-capped view of the repo for prompting
};

// Shallow-clones a repo into destDir via `git clone --depth 1`. Returns destDir.
// Throws std::runtime_error if the clone fails. No-op if destDir already exists.
std::string cloneRepo(const std::string& repoUrl, const std::string& destDir);

// Walks a repo and builds a bounded text snapshot: a file tree plus the
// contents of (small/text) files, capped so it's safe to paste into a prompt.
RepoSnapshot snapshotRepo(const std::string& root);

// Writes FileChange objects to disk under root (create/modify/delete). Returns touched paths.
std::vector<std::string> applyChanges(const std::string& root, const std::vector<FileChange>& changes);

} // namespace devcrew
