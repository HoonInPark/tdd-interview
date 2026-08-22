#pragma once

#include <string>

class Console {
 public:
  virtual ~Console() = default;

  // Returns false on end-of-file. `line` has the trailing newline stripped.
  virtual bool ReadLine(std::string& line) = 0;
  virtual void WriteLine(std::string const& text) = 0;
};
