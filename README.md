# tdd-interview

켄트 벡의 *Test-Driven Development: By Example* 절차로 CLI에서 실시간 인터뷰하고, Cursor 에이전트가 그 자리에서 실행합니다.

질문은 한국어입니다. 사용자는 테스트 명세만 씁니다. 감독 에이전트(Grok Extra High Fast)가 인터뷰하고, 실행 에이전트(Composer 2.5)가 산출물과 테스트를 만듭니다.

- `tdd-brief`: 테스트가 아닌 산출물
- `tdd-test`: 명세한 테스트만 (빨간 막대). Python은 pytest, C++는 gtest
- `tdd-green`: 나머지 기존 테스트만 초록

## 필요 조건

- Python 3.10 이상
- `CURSOR_API_KEY` (Cursor Dashboard → Integrations)
- Cursor Ultra 등 해당 모델에 접근 가능한 구독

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
export CURSOR_API_KEY=cursor_...
tdd-interview
tdd-interview --cwd PATH
tdd-interview --help
tdd-interview /resume
tdd-interview /resume --last
tdd-interview /resume --all
tdd-interview /resume <id>
```

- 인자 없음: 현재 디렉터리를 증분 루트로 인터뷰를 시작합니다.
- `--cwd PATH`: 그 경로를 증분 루트로 씁니다.
- 인터뷰에서 `/`를 치면 Codex처럼 명령 목록이 뜨고 화살표로 고릅니다 (`/resume`, `/quit`, `/help`).
- `/resume`: Codex/Claude와 같이 **현재 디렉터리** 세션만 보여 줍니다. 검색·Cwd/All·Active/Archived·Updated/Created를 바꿀 수 있습니다.
- `/resume --all`: 모든 디렉터리 세션을 보여 줍니다.
- `/resume --last`: 현재 디렉터리에서 가장 최근 세션입니다 (`--all`이면 전역 최근).
- `/resume <id>`: 현재 디렉터리를 먼저 찾고, 없으면 전역에서 하나일 때만 고릅니다.
- 세션은 `~/.tdd-interview/sessions/`에 남습니다.
- 끝내려면 `종료` 또는 `/quit`를 입력합니다.

로컬 Cursor 에이전트를 띄웁니다. 프로젝트/유저 `.cursor/agents` 룰은 읽지 않습니다.
