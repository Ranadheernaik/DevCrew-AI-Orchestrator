#include <filesystem>
#include <fstream>
#include <random>

#include "devcrew/repo.hpp"
#include "test_framework.hpp"

namespace fs = std::filesystem;
using namespace devcrew;

namespace {
fs::path makeTempDir() {
    static std::mt19937 rng(std::random_device{}());
    fs::path dir = fs::temp_directory_path() / ("devcrew_test_" + std::to_string(rng()));
    fs::create_directories(dir);
    return dir;
}

void writeFile(const fs::path& p, const std::string& content) {
    if (p.has_parent_path()) fs::create_directories(p.parent_path());
    std::ofstream(p) << content;
}
} // namespace

DEVCREW_TEST(snapshot_repo_lists_and_reads_files) {
    fs::path root = makeTempDir();
    writeFile(root / "a.py", "print('hi')");
    writeFile(root / "sub" / "b.py", "x = 1");
    writeFile(root / "node_modules" / "junk.js", "should be skipped");

    RepoSnapshot snap = snapshotRepo(root.string());

    bool hasA = false, hasB = false, hasNodeModules = false;
    for (const auto& f : snap.fileList) {
        if (f == "a.py") hasA = true;
        if (f == fs::path("sub") / "b.py") hasB = true;
        if (f.find("node_modules") != std::string::npos) hasNodeModules = true;
    }
    ASSERT_TRUE(hasA);
    ASSERT_TRUE(hasB);
    ASSERT_TRUE(!hasNodeModules);
    ASSERT_TRUE(snap.text.find("print('hi')") != std::string::npos);
    ASSERT_TRUE(snap.text.find("should be skipped") == std::string::npos);

    fs::remove_all(root);
}

DEVCREW_TEST(apply_changes_create_modify_delete) {
    fs::path root = makeTempDir();
    writeFile(root / "keep.txt", "old");

    std::vector<FileChange> changes = {
        {"new.py", "create", "print(1)", ""},
        {"keep.txt", "modify", "new", ""},
        {"nested/dir/file.txt", "create", "deep", ""},
    };
    std::vector<std::string> touched = applyChanges(root.string(), changes);
    ASSERT_EQ(touched.size(), (size_t)3);

    std::ifstream f1(root / "new.py");
    std::string c1((std::istreambuf_iterator<char>(f1)), std::istreambuf_iterator<char>());
    ASSERT_EQ(c1, std::string("print(1)"));

    std::ifstream f2(root / "keep.txt");
    std::string c2((std::istreambuf_iterator<char>(f2)), std::istreambuf_iterator<char>());
    ASSERT_EQ(c2, std::string("new"));

    ASSERT_TRUE(fs::exists(root / "nested" / "dir" / "file.txt"));

    applyChanges(root.string(), {{"new.py", "delete", "", ""}});
    ASSERT_TRUE(!fs::exists(root / "new.py"));

    fs::remove_all(root);
}
