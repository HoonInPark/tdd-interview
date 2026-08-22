#include "brief-renderer.h"

#include <sstream>

std::string BriefRenderer::Render(InterviewRecord const& rec) const {
  std::ostringstream out;
  out << "# TDD 구현 브리프\n\n";
  out << "이 문서는 구현 에이전트용 브리프입니다.\n\n";
  out << "- 테스트, 테스트 파일, 테스트 러너를 작성하지 마세요.\n";
  out << "- 테스트 목록은 사람이 소유합니다. 테스트 코드를 생성하지 마세요.\n";
  out << "- 이 증분을 넘어서 구현하지 마세요.\n\n";

  out << "## 증분 목표\n\n";
  out << rec.increment_goal << "\n\n";

  out << "## 테스트 목록\n\n";
  for (std::size_t i = 0; i < rec.test_list.size(); ++i) {
    out << "- " << rec.test_list[i] << "\n";
  }
  out << "\n";

  out << "## 첫 테스트 선택\n\n";
  out << rec.first_test << "\n\n";

  out << "## 단언부터 쓰기 (Assert First)\n\n";
  out << rec.assert_first << "\n\n";

  out << "## 테스트가 호출할 공개 API\n\n";
  out << rec.public_api << "\n\n";

  out << "## 초록 막대 전략\n\n";
  out << rec.green_strategy << "\n\n";

  out << "## 초록 직후 리팩터링\n\n";
  out << rec.refactor_debt << "\n\n";

  out << "## 이번 증분에서 안 할 것 (YAGNI)\n\n";
  out << rec.out_of_scope << "\n\n";

  out << "## 구현 제약\n\n";
  out << rec.implementation_constraints << "\n\n";

  out << "## 에이전트가 만들 산출물\n\n";
  out << rec.non_test_artifacts << "\n";

  return out.str();
}
