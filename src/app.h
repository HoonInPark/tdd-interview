#pragma once

#include "brief-renderer.h"
#include "brief-sink.h"
#include "console.h"
#include "interviewer.h"

#include <memory>
#include <string>

struct AppCfg {
  std::string output_path;
  bool allow_overwrite;
  bool show_help;
  bool parse_err;
  std::string err_msg;
};

class App {
 public:
  App(
      std::shared_ptr<Console> console,
      std::shared_ptr<Interviewer> interviewer,
      std::shared_ptr<BriefSink> sink,
      BriefRenderer renderer,
      std::string output_path
  );

  static AppCfg ParseArgs(int argc, char** argv);
  static void WriteHelp(Console& console);

  int Run();

 private:
  void PrintCurrent() const;

  std::shared_ptr<Console> console_;
  std::shared_ptr<Interviewer> interviewer_;
  std::shared_ptr<BriefSink> sink_;
  BriefRenderer renderer_;
  std::string output_path_;
};
