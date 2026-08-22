#pragma once

#include "console.h"

class StdioConsole : public Console {
 public:
  StdioConsole();
  ~StdioConsole() override = default;

  bool ReadLine(std::string& line) override;
  void WriteLine(std::string const& text) override;
};
