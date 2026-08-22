#include "app.h"

#include <exception>
#include <stdexcept>
#include <utility>

App::App(
    std::shared_ptr<Console> console,
    std::shared_ptr<Interviewer> interviewer,
    std::shared_ptr<BriefSink> sink,
    BriefRenderer renderer,
    std::string output_path
)
    : console_(std::move(console)),
      interviewer_(std::move(interviewer)),
      sink_(std::move(sink)),
      renderer_(std::move(renderer)),
      output_path_(std::move(output_path)) {
  if (!console_ || !interviewer_ || !sink_) {
    throw std::invalid_argument(
        "App requires console, interviewer, and sink"
    );
  }
}

AppCfg App::ParseArgs(int argc, char** argv) {
  AppCfg cfg;
  cfg.output_path = "./tdd-brief.md";
  cfg.allow_overwrite = false;
  cfg.show_help = false;
  cfg.parse_err = false;

  // Reserved: future --interviewer and --sink kind flags. Do not invent
  // AgentInterviewer or AgentBriefSink types.
  for (int i = 1; i < argc; ++i) {
    std::string arg(argv[i]);
    if (arg == "--help") {
      cfg.show_help = true;
      continue;
    }
    if (arg == "--output") {
      if (i + 1 >= argc) {
        cfg.parse_err = true;
        cfg.err_msg = "--output 경로가 없습니다.";
        return cfg;
      }
      ++i;
      cfg.output_path = argv[i];
      if (cfg.output_path.empty()) {
        cfg.parse_err = true;
        cfg.err_msg = "--output 경로가 비어 있습니다.";
        return cfg;
      }
      cfg.allow_overwrite = true;
      continue;
    }
    cfg.parse_err = true;
    cfg.err_msg = "알 수 없는 인자: " + arg;
    return cfg;
  }
  return cfg;
}

void App::WriteHelp(Console& console) {
  console.WriteLine("사용법: tdd-interview [--output PATH]");
  console.WriteLine(
      "  --output PATH  브리프 Markdown 경로. 파일이 있어도 덮어씁니다."
  );
  console.WriteLine(
      "  (인자 없음)    ./tdd-brief.md 에 씁니다. 이미 있으면 실패합니다."
  );
  console.WriteLine("  --help         이 도움말을 출력합니다.");
}

int App::Run() {
  while (!interviewer_->Done()) {
    PrintCurrent();
    std::string line;
    if (!console_->ReadLine(line)) {
      console_->WriteLine("입력이 끝났습니다. 브리프를 쓰지 않습니다.");
      return 1;
    }
    interviewer_->Submit(line);
  }

  std::string markdown = renderer_.Render(interviewer_->Record());
  try {
    sink_->Write(markdown);
  } catch (std::exception const& ex) {
    console_->WriteLine(ex.what());
    return 1;
  }
  console_->WriteLine(output_path_);
  return 0;
}

void App::PrintCurrent() const {
  Prompt current = interviewer_->Current();
  console_->WriteLine(current.title);
  console_->WriteLine(current.prompt);
  console_->WriteLine(current.hint);
  if (current.extra.empty()) {
    return;
  }
  console_->WriteLine(current.extra);
}
