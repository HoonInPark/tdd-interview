# tdd-interview

켄트 벡의 *Test-Driven Development: By Example* 절차로 CLI에서 인터뷰한 뒤, 구현 에이전트용 Markdown 브리프를 만듭니다.

질문은 한국어입니다. 답은 번역하지 않고 입력한 그대로 저장합니다. 생성되는 브리프는 테스트·테스트 파일·테스트 러너를 쓰지 말라고 지시합니다. 테스트는 사람이 작성합니다.

## 필요 조건

- CMake 3.16 이상
- C++17 컴파일러

## 빌드

```bash
cmake -S . -B build
cmake --build build
```

실행 파일은 `build/tdd-interview`입니다. 같은 디렉터리의 `libtdd-interview.so`가 필요합니다.

## 사용

```bash
./build/tdd-interview
./build/tdd-interview --output PATH
./build/tdd-interview --help
```

- 인자 없음: `./tdd-brief.md`에 씁니다. 파일이 이미 있으면 실패합니다.
- `--output PATH`: 해당 경로에 씁니다. 파일이 있어도 덮어씁니다.
- 인터뷰가 끝나면 출력 경로를 한 줄로 인쇄합니다.

10단계 질문(증분 목표, 테스트 목록, 첫 테스트, Assert First, 공개 API, 초록 전략, 리팩터링, YAGNI, 구현 제약, 비-테스트 산출물)을 순서대로 답하면 브리프가 나옵니다. 테스트 목록은 한 줄에 이름 하나, 빈 줄로 끝냅니다.

## 브리프를 에이전트에 넘길 때

생성된 Markdown을 구현 에이전트에게 주고, 테스트 이외(CMake, 헤더, 구현, 앱 골격 등)만 작성하게 하면 됩니다. 테스트는 인터뷰에서 정한 목록으로 직접 작성합니다.
