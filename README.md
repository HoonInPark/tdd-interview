# tdd-interview

켄트 벡의 *Test-Driven Development: By Example* 절차로 CLI에서 실시간 인터뷰하고, 세션마다 Cursor 클라우드 VM에서 실행합니다.

질문은 한국어입니다. 사용자는 테스트 명세만 씁니다. 감독 에이전트(Grok Extra High Fast)가 인터뷰하고, 실행 에이전트(Composer 2.5)가 산출물·테스트·초록 구현을 만듭니다.

인터뷰 화면 위에는 켄트 벡이 책에서 쓰던 **To-do 목록**이 대시보드처럼 항상 붙어 있습니다. 해야 할 것과 완료된 것이 같이 보이고, git remote(없으면 `--cwd`) 기준으로 프로젝트마다 따로 저장됩니다.

- `tdd-brief`: 빨간 테스트 이후(또는 최초 부트스트랩) 스텁만. 동작 없음
- `tdd-test`: 명세한 테스트만 (빨간 막대)
- `tdd-green`: 명세한 테스트를 선택한 전략으로 초록, 전체 스위트 초록
- `tdd-refactor`: 합의한 중복만 제거 (초록 막대, 동작 변경 없음)

## 필요 조건

- Python 3.10 이상
- Cursor 계정 (브라우저 로그인) 또는 `CURSOR_API_KEY`
- Cursor Ultra 등 해당 모델에 접근 가능한 구독

아이디/비밀번호를 CLI에 직접 넣는 방식은 공식 Agent API가 아닙니다. Cursor 웹 로그인(브라우저) 또는 Dashboard API 키를 씁니다.

## 설치

레포에서 한 번:

```bash
python3 -m pip install --user .
# 또는
pipx install .
```

그다음 어디서든:

```bash
tdd-interview
```

`~/.local/bin`이 PATH에 있어야 합니다. 레포 안에서 `tdd-interview install`을 실행해도 됩니다.

## 사용

```bash
tdd-interview login
tdd-interview
tdd-interview --cwd PATH
tdd-interview --help
tdd-interview status
tdd-interview logout
tdd-interview /resume
tdd-interview /resume --last
tdd-interview /resume --all
tdd-interview /resume <id>
```

- `tdd-interview login`: 브라우저에서 Cursor 계정으로 로그인합니다. 공식 SDK가 사용자 API 키를 발급해 `~/.cursor/sdk/auth.json`에 저장합니다. 이후 `CURSOR_API_KEY` 없이 실행됩니다.
- 키가 없고 TTY이면 첫 실행 때 로그인을 엽니다.
- CI나 자동화는 `CURSOR_API_KEY`를 쓰면 됩니다 (Cursor Dashboard → API Keys).
- `agent login` / `cursor-agent login`은 Cursor CLI 세션용입니다. Python SDK 키를 만들지 않습니다.

- 인자 없음: 현재 디렉터리를 세션 식별 경로로 인터뷰를 시작합니다.
- `--cwd PATH`: 그 경로를 세션 식별에 씁니다.
- 인터뷰에서 `/`를 치면 Codex처럼 명령 목록이 뜨고 화살표로 고릅니다 (`/todo`, `/tutorial`, `/resume`, `/quit`, `/help`).
- `/tutorial`: 인터뷰 화면을 잠시 닫고 켄트 벡 Part I Money 예제를 단계로 봅니다. 오른쪽은 다음, 왼쪽은 이전, Esc는 인터뷰로 돌아갑니다.
- `/todo add 항목`, `/todo done 번호또는내용`, `/todo undone 번호또는내용` 으로 대시보드를 직접 고칠 수 있습니다. 감독 에이전트도 책에서처럼 목록을 갱신합니다.
- To-do 는 `~/.tdd-interview/todos/` 에 프로젝트 단위로 남습니다. 세션을 바꿔도 같은 프로젝트면 목록이 이어집니다.
- `/resume`: Codex/Claude와 같이 **현재 디렉터리** 세션만 보여 줍니다. 검색·Cwd/All·Active/Archived·Updated/Created를 바꿀 수 있습니다.
- `/resume --all`: 모든 디렉터리 세션을 보여 줍니다.
- `/resume --last`: 현재 디렉터리에서 가장 최근 세션입니다 (`--all`이면 전역 최근).
- `/resume <id>`: 현재 디렉터리를 먼저 찾고, 없으면 전역에서 하나일 때만 고릅니다.
- 세션은 `~/.tdd-interview/sessions/`에 남습니다.
- 끝내려면 `종료` 또는 `/quit`를 입력합니다.

이 호스트는 중계기입니다. 쓰기/컴파일/테스트/실행은 세션마다 Cursor 클라우드 VM에서 이루어집니다. 동시 세션은 서로 다른 VM입니다. git `origin` URL이 있으면 그 저장소를 클론하고, 없으면 빈 VM입니다. 커밋되지 않은 로컬 파일은 올라가지 않습니다(API 한계). 프로젝트/유저 `.cursor/agents` 룰은 읽지 않습니다.

원격으로 붙는 방법: [docs/remote-access.md](docs/remote-access.md)

## 테스트

```bash
python3 -m unittest discover -s tests -t .
```
