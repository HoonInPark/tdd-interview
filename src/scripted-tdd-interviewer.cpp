#include "scripted-tdd-interviewer.h"

#include <cctype>

namespace {

char const kGreenStrategyOptions[] =
    "가짜로 구현하기 / fake it\n"
    "명백한 구현 / obvious implementation\n"
    "삼각측량 / triangulation";

}  // namespace

ScriptedTddInterviewer::ScriptedTddInterviewer()
    : step_(Step::kIncrementGoal) {}

bool ScriptedTddInterviewer::Done() const {
  return step_ == Step::kDone;
}

Prompt ScriptedTddInterviewer::Current() const {
  Prompt p = PromptFor(step_);
  p.extra = extra_;
  return p;
}

void ScriptedTddInterviewer::Submit(std::string const& answer) {
  if (step_ == Step::kDone) {
    return;
  }

  extra_.clear();

  if (step_ == Step::kTestList) {
    if (Trim(answer).empty()) {
      if (rec_.test_list.empty()) {
        return;
      }
      Advance();
      return;
    }
    rec_.test_list.push_back(answer);
    return;
  }

  if (step_ == Step::kFirstTest) {
    if (Trim(answer).empty()) {
      return;
    }
    if (!MatchesTestName(answer)) {
      extra_ = NumberedTestList();
      return;
    }
    rec_.first_test = answer;
    Advance();
    return;
  }

  if (step_ == Step::kGreenStrategy) {
    if (Trim(answer).empty()) {
      return;
    }
    if (!IsAcceptedGreenStrategy(answer)) {
      extra_ = kGreenStrategyOptions;
      return;
    }
    rec_.green_strategy = answer;
    Advance();
    return;
  }

  if (step_ == Step::kIncrementGoal) {
    AcceptRequired(rec_.increment_goal, answer);
    return;
  }
  if (step_ == Step::kAssertFirst) {
    AcceptRequired(rec_.assert_first, answer);
    return;
  }
  if (step_ == Step::kPublicApi) {
    AcceptRequired(rec_.public_api, answer);
    return;
  }
  if (step_ == Step::kRefactorDebt) {
    AcceptRequired(rec_.refactor_debt, answer);
    return;
  }
  if (step_ == Step::kOutOfScope) {
    AcceptRequired(rec_.out_of_scope, answer);
    return;
  }
  if (step_ == Step::kImplementationConstraints) {
    AcceptRequired(rec_.implementation_constraints, answer);
    return;
  }
  if (step_ == Step::kNonTestArtifacts) {
    AcceptRequired(rec_.non_test_artifacts, answer);
    return;
  }
}

InterviewRecord ScriptedTddInterviewer::Record() const {
  return rec_;
}

void ScriptedTddInterviewer::Advance() {
  if (step_ == Step::kDone) {
    return;
  }
  step_ = static_cast<Step>(static_cast<int>(step_) + 1);
}

std::string ScriptedTddInterviewer::Trim(std::string const& text) const {
  std::size_t begin = 0;
  while (begin < text.size() &&
         std::isspace(static_cast<unsigned char>(text[begin])) != 0) {
    ++begin;
  }
  std::size_t end = text.size();
  while (end > begin &&
         std::isspace(static_cast<unsigned char>(text[end - 1])) != 0) {
    --end;
  }
  return text.substr(begin, end - begin);
}

bool ScriptedTddInterviewer::StartsWithIgnoreAsciiCase(
    std::string const& text,
    std::string const& prefix
) const {
  if (text.size() < prefix.size()) {
    return false;
  }
  for (std::size_t i = 0; i < prefix.size(); ++i) {
    unsigned char a = static_cast<unsigned char>(text[i]);
    unsigned char b = static_cast<unsigned char>(prefix[i]);
    if (std::tolower(a) != std::tolower(b)) {
      return false;
    }
  }
  return true;
}

bool ScriptedTddInterviewer::MatchesTestName(std::string const& answer) const {
  std::string trimmed = Trim(answer);
  for (std::size_t i = 0; i < rec_.test_list.size(); ++i) {
    if (Trim(rec_.test_list[i]) == trimmed) {
      return true;
    }
  }
  return false;
}

bool ScriptedTddInterviewer::IsAcceptedGreenStrategy(
    std::string const& answer
) const {
  std::string trimmed = Trim(answer);
  if (StartsWithIgnoreAsciiCase(trimmed, "fake it")) {
    return true;
  }
  if (StartsWithIgnoreAsciiCase(trimmed, "obvious implementation")) {
    return true;
  }
  if (StartsWithIgnoreAsciiCase(trimmed, "triangulation")) {
    return true;
  }
  if (StartsWithIgnoreAsciiCase(trimmed, "가짜로 구현하기")) {
    return true;
  }
  if (StartsWithIgnoreAsciiCase(trimmed, "명백한 구현")) {
    return true;
  }
  if (StartsWithIgnoreAsciiCase(trimmed, "삼각측량")) {
    return true;
  }
  return false;
}

std::string ScriptedTddInterviewer::NumberedTestList() const {
  std::string text;
  for (std::size_t i = 0; i < rec_.test_list.size(); ++i) {
    text += std::to_string(i + 1);
    text += ". ";
    text += rec_.test_list[i];
    if (i + 1 < rec_.test_list.size()) {
      text += "\n";
    }
  }
  return text;
}

Prompt ScriptedTddInterviewer::PromptFor(Step step) const {
  Prompt p;
  if (step == Step::kIncrementGoal) {
    p.title = "증분 목표";
    p.prompt =
        "TDD는 제품 전체가 아니라 '지금 만들 한 조각'에서 시작합니다.\n"
        "이번 증분(increment)이 끝났을 때 존재해야 할 동작을 딱 한 문장으로 "
        "적어 주세요.\n"
        "\"~하면 ~된다\" 형태로 관찰 가능한 행동을 쓰면 좋습니다.";
    p.hint = "예: \"5달러 곱하기 2를 하면 10달러가 된다\"처럼 한 문장으로.";
    return p;
  }
  if (step == Step::kTestList) {
    p.title = "테스트 목록";
    p.prompt =
        "Kent Beck은 코딩 전에 머릿속의 할 일을 '테스트 목록'으로 꺼내 "
        "놓으라고 합니다.\n"
        "이번 증분을 완성하는 데 필요한 테스트 이름을 한 줄에 하나씩 입력해 "
        "주세요.\n"
        "완벽할 필요 없습니다. 생각나는 대로 적고, 다 적었으면 빈 줄을 "
        "입력해 목록을 끝내세요.";
    p.hint =
        "한 줄에 테스트 이름 하나. 빈 줄을 입력하면 목록 작성이 끝납니다.";
    return p;
  }
  if (step == Step::kFirstTest) {
    p.title = "첫 테스트 선택";
    p.prompt =
        "목록에서 가장 먼저 실패시킬 테스트 하나를 고르세요.\n"
        "가장 작고, 가장 확실하게 배울 수 있는 것이 좋은 첫 테스트입니다.\n"
        "'아기 걸음(baby steps)'을 기억하세요. 위 테스트 목록에 있는 이름을 "
        "그대로 적어 주세요.";
    p.hint = "테스트 목록 중 가장 작고 단순한 것 하나의 이름을 그대로 입력.";
    return p;
  }
  if (step == Step::kAssertFirst) {
    p.title = "단언부터 쓰기 (Assert First)";
    p.prompt =
        "Beck의 'Assert First' 패턴은 테스트를 단언(assert)부터 거꾸로 "
        "쓰라고 합니다.\n"
        "이 첫 테스트가 성공했다고 판정하려면 정확히 어떤 값이 어떤 값과 "
        "같아야 하나요?\n"
        "기대값(expected)과 실패 조건을 구체적인 값으로 적어 주세요.";
    p.hint =
        "예: \"result.amount == 10 이어야 하고, 다르면 실패\"처럼 구체적 "
        "값으로.";
    return p;
  }
  if (step == Step::kPublicApi) {
    p.title = "테스트가 호출할 공개 API";
    p.prompt =
        "테스트는 아직 존재하지 않는 코드의 '이상적인 사용법'을 먼저 "
        "정의합니다.\n"
        "이 테스트가 호출할 함수/메서드의 이름, 인자(타입 포함), 반환 타입을 "
        "적어 주세요.\n"
        "구현 에이전트는 이 시그니처 그대로 코드를 만들게 됩니다.";
    p.hint =
        "예: \"Dollar::times(int multiplier) -> Dollar\" 형식으로 "
        "이름·인자·반환.";
    return p;
  }
  if (step == Step::kGreenStrategy) {
    p.title = "초록 막대 전략";
    p.prompt =
        "테스트를 빨강에서 초록으로 만드는 Beck의 세 가지 전략이 있습니다.\n"
        "상수를 그대로 반환하는 '가짜로 구현하기(fake it)', 확신이 있을 때 "
        "바로 짜는 '명백한 구현(obvious implementation)',\n"
        "예제를 늘려 일반화를 강제하는 '삼각측량(triangulation)'.\n"
        "이번에는 어떤 전략으로 초록을 만들지 하나를 골라 적고, 이유를 한 줄 "
        "덧붙여 주세요.";
    p.hint =
        "fake it / obvious implementation / triangulation 중 하나 + 이유 "
        "한 줄.";
    return p;
  }
  if (step == Step::kRefactorDebt) {
    p.title = "초록 직후 리팩터링";
    p.prompt =
        "초록 막대는 끝이 아니라 리팩터링의 시작입니다.\n"
        "테스트가 통과한 직후에 제거할 중복이나 고칠 이름이 있다면 미리 "
        "적어 주세요.\n"
        "특히 fake it을 골랐다면 상수와 실제 로직 사이의 중복이 첫 번째 "
        "부채입니다.\n"
        "아직 없다면 \"없음\"이라고 적어도 됩니다.";
    p.hint = "제거할 중복, 바꿀 이름을 적거나 \"없음\"이라고 입력.";
    return p;
  }
  if (step == Step::kOutOfScope) {
    p.title = "이번 증분에서 안 할 것 (YAGNI)";
    p.prompt =
        "\"You Aren't Gonna Need It\" — 지금 필요 없는 것은 만들지 "
        "않습니다.\n"
        "이번 증분에서 의도적으로 다루지 않을 기능이나 경우를 적어 주세요.\n"
        "구현 에이전트가 과잉 구현하지 않도록 경계선을 그어 주는 단계입니다.";
    p.hint =
        "예: \"통화 변환, 에러 처리, 영속성은 이번 증분에서 제외\"처럼 나열.";
    return p;
  }
  if (step == Step::kImplementationConstraints) {
    p.title = "구현 제약";
    p.prompt =
        "구현 에이전트가 지켜야 할 기술적 제약을 알려 주세요.\n"
        "언어와 표준(예: C++17), 빌드 시스템, 테스트 프레임워크, "
        "허용/금지 의존성을 적으면 됩니다.\n"
        "사람인 당신은 테스트만 작성하고, 나머지는 전부 에이전트가 이 제약 "
        "안에서 만듭니다.";
    p.hint =
        "예: \"C++17, CMake, GoogleTest, 외부 라이브러리 금지\"처럼 한두 "
        "줄로.";
    return p;
  }
  if (step == Step::kNonTestArtifacts) {
    p.title = "에이전트가 만들 산출물";
    p.prompt =
        "마지막으로, 테스트를 제외하고 구현 에이전트가 반드시 생성해야 할 "
        "파일과 구조를 나열해 주세요.\n"
        "예를 들어 CMakeLists.txt, 헤더 파일, 소스 파일, 앱 골격 등입니다.\n"
        "테스트 파일은 여기 적지 마세요. 그것은 당신이 직접 작성합니다.";
    p.hint =
        "예: \"CMakeLists.txt, include/money.h, src/money.cpp\"처럼 파일 "
        "목록으로.";
    return p;
  }
  return p;
}

void ScriptedTddInterviewer::AcceptRequired(
    std::string& dest,
    std::string const& answer
) {
  if (Trim(answer).empty()) {
    return;
  }
  dest = answer;
  Advance();
}
