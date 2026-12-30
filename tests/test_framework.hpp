#pragma once
#include <functional>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

// A tiny self-registering test framework, so devcrew_tests has no external
// dependency (e.g. GoogleTest/Catch2). Not meant to replace a real framework
// for a bigger project -- just enough to keep the offline unit tests honest.

namespace devcrew_test {

struct TestCase {
    std::string name;
    std::function<void()> fn;
};

inline std::vector<TestCase>& registry() {
    static std::vector<TestCase> tests;
    return tests;
}

struct Registrar {
    Registrar(const std::string& name, std::function<void()> fn) { registry().push_back({name, std::move(fn)}); }
};

struct AssertionFailure {
    std::string message;
};

inline int runAll() {
    int passed = 0, failed = 0;
    for (const auto& test : registry()) {
        try {
            test.fn();
            std::cout << "[PASS] " << test.name << "\n";
            passed++;
        } catch (const AssertionFailure& af) {
            std::cout << "[FAIL] " << test.name << ": " << af.message << "\n";
            failed++;
        } catch (const std::exception& e) {
            std::cout << "[FAIL] " << test.name << " (exception): " << e.what() << "\n";
            failed++;
        }
    }
    std::cout << "\n" << passed << " passed, " << failed << " failed, " << registry().size() << " total\n";
    return failed == 0 ? 0 : 1;
}

} // namespace devcrew_test

#define DEVCREW_TEST(name)                                                                                           \
    void name();                                                                                                     \
    static devcrew_test::Registrar registrar_##name(#name, name);                                                    \
    void name()

#define ASSERT_TRUE(cond)                                                                                            \
    do {                                                                                                             \
        if (!(cond)) {                                                                                               \
            std::ostringstream oss;                                                                                  \
            oss << "ASSERT_TRUE failed: " #cond " at " << __FILE__ << ":" << __LINE__;                               \
            throw devcrew_test::AssertionFailure{oss.str()};                                                         \
        }                                                                                                            \
    } while (0)

#define ASSERT_EQ(a, b)                                                                                              \
    do {                                                                                                             \
        auto va = (a);                                                                                               \
        auto vb = (b);                                                                                               \
        if (!(va == vb)) {                                                                                           \
            std::ostringstream oss;                                                                                  \
            oss << "ASSERT_EQ failed: " #a " != " #b " (" << va << " vs " << vb << ") at " << __FILE__ << ":"        \
                << __LINE__;                                                                                         \
            throw devcrew_test::AssertionFailure{oss.str()};                                                         \
        }                                                                                                            \
    } while (0)
