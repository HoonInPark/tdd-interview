#pragma once

#include "interviewer.h"

#include <string>

class BriefRenderer {
 public:
  std::string Render(InterviewRecord const& rec) const;
};
