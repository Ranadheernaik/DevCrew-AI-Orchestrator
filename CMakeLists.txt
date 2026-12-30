cmake_minimum_required(VERSION 3.16)
project(devcrew LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(CURL REQUIRED)

# --- core library: everything except main.cpp, reused by the CLI and tests ---
add_library(devcrew_core
    src/config.cpp
    src/llm.cpp
    src/repo.cpp
    src/executor.cpp
    src/report.cpp
    src/orchestrator.cpp
    src/agents/base_agent.cpp
    src/agents/project_manager.cpp
    src/agents/code_analyst.cpp
    src/agents/research.cpp
    src/agents/planning.cpp
    src/agents/coder.cpp
    src/agents/tester.cpp
    src/agents/reviewer.cpp
)

target_include_directories(devcrew_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
    ${CMAKE_CURRENT_SOURCE_DIR}/third_party
)

target_link_libraries(devcrew_core PUBLIC CURL::libcurl)

# --- CLI executable ---
add_executable(devcrew src/main.cpp)
target_link_libraries(devcrew PRIVATE devcrew_core)

# --- offline unit tests (no API key / network needed) ---
option(DEVCREW_BUILD_TESTS "Build the devcrew_tests executable" ON)
if(DEVCREW_BUILD_TESTS)
    add_executable(devcrew_tests
        tests/test_main.cpp
        tests/test_json_extract.cpp
        tests/test_repo.cpp
        tests/test_orchestrator.cpp
    )
    target_include_directories(devcrew_tests PRIVATE tests)
    target_link_libraries(devcrew_tests PRIVATE devcrew_core)
endif()
