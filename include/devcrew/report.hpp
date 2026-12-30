#pragma once
#include <string>

#include "devcrew/models.hpp"

namespace devcrew {

// Renders a RunReport as a readable markdown document.
std::string renderMarkdown(const RunReport& report);

} // namespace devcrew
