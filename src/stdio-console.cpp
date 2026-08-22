#include "stdio-console.h"

#include <clocale>
#include <iostream>
#include <locale>
#include <stdexcept>

StdioConsole::StdioConsole() {
  std::setlocale(LC_ALL, "");
  try {
    std::locale::global(std::locale(""));
  } catch (std::runtime_error const&) {
  }
  std::cin.imbue(std::locale());
  std::cout.imbue(std::locale());
}

bool StdioConsole::ReadLine(std::string& line) {
  if (!std::getline(std::cin, line)) {
    return false;
  }
  if (!line.empty() && line.back() == '\r') {
    line.pop_back();
  }
  return true;
}

void StdioConsole::WriteLine(std::string const& text) {
  std::cout << text << '\n' << std::flush;
}
