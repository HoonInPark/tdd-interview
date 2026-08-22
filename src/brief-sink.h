#pragma once

#include <string>

class BriefSink {
 public:
  virtual ~BriefSink() = default;

  virtual void Write(std::string const& markdown) = 0;
};
