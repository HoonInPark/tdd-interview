#include "app.h"
#include "brief-renderer.h"
#include "file-brief-sink.h"
#include "scripted-tdd-interviewer.h"
#include "stdio-console.h"

#include <exception>
#include <memory>

int main(int argc, char** argv) {
  std::shared_ptr<Console> console = std::make_shared<StdioConsole>();
  AppCfg cfg = App::ParseArgs(argc, argv);
  if (cfg.parse_err) {
    console->WriteLine(cfg.err_msg);
    App::WriteHelp(*console);
    return 1;
  }
  if (cfg.show_help) {
    App::WriteHelp(*console);
    return 0;
  }

  std::shared_ptr<Interviewer> interviewer =
      std::make_shared<ScriptedTddInterviewer>();
  BriefRenderer renderer;
  try {
    std::shared_ptr<BriefSink> sink =
        std::make_shared<FileBriefSink>(cfg.output_path, cfg.allow_overwrite);
    App app(console, interviewer, sink, renderer, cfg.output_path);
    return app.Run();
  } catch (std::exception const& ex) {
    console->WriteLine(ex.what());
    return 1;
  }
}
