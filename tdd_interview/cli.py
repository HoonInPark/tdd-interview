from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from tdd_interview import session
from tdd_interview import tui


HELP = """사용법: tdd-interview [--cwd PATH]
       tdd-interview /resume
       tdd-interview /resume --last
       tdd-interview /resume --all
       tdd-interview /resume <id>
       tdd-interview install
  --cwd PATH     인터뷰하는 증분 루트. 기본은 현재 디렉터리.
  /resume        현재 디렉터리 세션 목록에서 이어갑니다 (Codex/Claude와 동일).
  /resume --last 현재 디렉터리에서 가장 최근 세션을 이어갑니다.
  /resume --all  모든 디렉터리 세션을 보여 줍니다.
  /resume <id>   해당 세션(또는 고유 접두사). 현재 디렉터리를 먼저 보고,
                 없으면 전역에서 하나일 때만 고릅니다.
  install        PATH에 tdd-interview를 넣습니다 (어디서든 실행).
  --help         이 도움말을 출력합니다.
세션은 ~/.tdd-interview/sessions/ 에 저장됩니다.
CURSOR_API_KEY 가 필요합니다.
테스트: Python은 pytest, C++는 gtest.
"""


@dataclass
class Parsed:
    help: bool = False
    parse_err: bool = False
    err_msg: str = ""
    mode: str = "new"
    cwd: str = ""
    resume_id: str = ""
    resume_all: bool = False


def parse_args(argv: list[str]) -> Parsed:
    parsed = Parsed(cwd=os.getcwd())
    saw_resume = False
    resume_has_target = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            parsed.help = True
            return parsed
        if arg == "--cwd":
            if i + 1 >= len(argv):
                parsed.parse_err = True
                parsed.err_msg = "--cwd 경로가 없습니다."
                return parsed
            i += 1
            parsed.cwd = argv[i]
            if not parsed.cwd:
                parsed.parse_err = True
                parsed.err_msg = "--cwd 경로가 비어 있습니다."
                return parsed
            i += 1
            continue
        if not saw_resume and arg == "install":
            parsed.mode = "install"
            i += 1
            continue
        if not saw_resume and arg in ("resume", "/resume"):
            saw_resume = True
            parsed.mode = "resume_picker"
            i += 1
            continue
        if saw_resume:
            if arg == "--all":
                parsed.resume_all = True
                i += 1
                continue
            if resume_has_target:
                parsed.parse_err = True
                parsed.err_msg = "/resume 뒤에는 --last, --all, 또는 세션 ID만 올 수 있습니다."
                return parsed
            if arg == "--last":
                parsed.mode = "resume_last"
                resume_has_target = True
                i += 1
                continue
            if arg.startswith("-"):
                parsed.parse_err = True
                parsed.err_msg = "알 수 없는 인자: " + arg
                return parsed
            parsed.mode = "resume_id"
            parsed.resume_id = arg
            resume_has_target = True
            i += 1
            continue
        parsed.parse_err = True
        parsed.err_msg = "알 수 없는 인자: " + arg
        return parsed
    return parsed


def _print_assistant(message: object) -> None:
    kind = getattr(message, "type", None)
    if kind != "assistant":
        return
    inner = getattr(message, "message", None)
    content = getattr(inner, "content", None) if inner is not None else None
    if not content:
        return
    for block in content:
        if getattr(block, "type", None) == "text":
            text = getattr(block, "text", "")
            if text:
                sys.stdout.write(text)
    sys.stdout.flush()


def run_turn(agent: object, prompt: str) -> int:
    from cursor_sdk import CursorAgentError

    try:
        run = agent.send(prompt)
        agent_id = getattr(agent, "agent_id", "")
        run_id = getattr(run, "id", "")
        print(f"[tdd-interview] agent={agent_id} run={run_id}", file=sys.stderr)
        for message in run.messages():
            _print_assistant(message)
        result = run.wait()
    except CursorAgentError as err:
        retryable = getattr(err, "is_retryable", False)
        print(
            f"기동 실패: {err} retryable={retryable}",
            file=sys.stderr,
        )
        return 1
    status = getattr(result, "status", None)
    if status == "error":
        print(f"실행 실패: {getattr(result, 'id', '')}", file=sys.stderr)
        return 2
    sys.stdout.write("\n")
    sys.stdout.flush()
    return 0


def start_prompt(cwd: str) -> str:
    from tdd_interview.prompts import SUPERVISOR

    return (
        SUPERVISOR
        + "\n\n---\n"
        + "Start the live TDD interview now. Increment cwd: "
        + cwd
        + ". Ask the first question in Korean. Do not launch a worker until "
        + "the user has given enough specification. Do not edit files."
    )


def _scope_cwd(parsed: Parsed) -> str | None:
    if parsed.resume_all:
        return None
    return str(Path(parsed.cwd).expanduser().resolve())


def pick_session(
    items: list[session.Session],
    show_cwd: bool,
    cwd: str | None = None,
) -> session.Session | None:
    picked = tui.pick_session_interactive(
        items,
        cwd=cwd,
        cwd_only=not show_cwd,
    )
    if picked is not None or tui.is_tty():
        return picked
    if not items:
        print("저장된 세션이 없습니다.")
        return None
    print("저장된 세션:")
    for index, item in enumerate(items, start=1):
        status = "완료" if item.completed else "진행중"
        print(f"{index}. {item.id}  {item.updated_at}  {status}")
        print(f"   {item.summary}")
        if show_cwd:
            print(f"   {item.cwd}")
    print("번호 또는 세션 ID를 입력하세요:")
    try:
        choice = sys.stdin.readline()
    except EOFError:
        print("입력이 끝났습니다.")
        return None
    choice = choice.strip()
    if not choice:
        print("선택이 비어 있습니다.")
        return None
    if choice.isdigit():
        number = int(choice)
        if number < 1 or number > len(items):
            print("올바르지 않은 번호입니다.")
            return None
        return items[number - 1]
    try:
        return session.load(choice, cwd=None if show_cwd else items[0].cwd)
    except (OSError, ValueError) as err:
        print(str(err))
        return None


def resolve_resume(parsed: Parsed) -> session.Session | None:
    scoped = _scope_cwd(parsed)
    if parsed.mode == "resume_last":
        items = session.list_sessions(cwd=scoped)
        if not items:
            print("저장된 세션이 없습니다.")
            return None
        return items[0]
    if parsed.mode == "resume_id":
        try:
            return session.load(parsed.resume_id, cwd=scoped)
        except (OSError, ValueError) as err:
            print(str(err))
            return None
    items = session.list_sessions()
    return pick_session(items, show_cwd=parsed.resume_all, cwd=scoped)


def repo_root() -> Path | None:
    here = Path(__file__).resolve().parent.parent
    if (here / "pyproject.toml").is_file():
        return here
    return None


def install_command() -> int:
    import shutil
    import subprocess

    root = repo_root()
    if root is None:
        if shutil.which("tdd-interview"):
            print("이미 PATH에 tdd-interview가 있습니다.")
            return 0
        print("소스 레포에서 tdd-interview install 을 실행하세요.", file=sys.stderr)
        return 1
    pipx = shutil.which("pipx")
    if pipx:
        result = subprocess.run(
            [pipx, "install", "--force", str(root)],
            check=False,
        )
        if result.returncode == 0:
            print("이제 어디서든 tdd-interview 를 실행할 수 있습니다.")
            return 0
    python = shutil.which("python3") or sys.executable
    result = subprocess.run(
        [python, "-m", "pip", "install", "--user", str(root)],
        check=False,
    )
    if result.returncode != 0:
        print("설치에 실패했습니다. pipx 또는 python3 -m pip install --user 를 확인하세요.", file=sys.stderr)
        return 1
    local_bin = Path.home() / ".local" / "bin"
    print(f"설치했습니다. {local_bin} 이 PATH에 있는지 확인하세요.")
    print("이제 어디서든 tdd-interview 를 실행할 수 있습니다.")
    return 0


def require_api_key() -> str | None:
    key = os.environ.get("CURSOR_API_KEY", "").strip()
    if key:
        return key
    print("CURSOR_API_KEY가 없습니다.", file=sys.stderr)
    return None


def persist_agent(state: session.Session, agent: object, summary: str = "") -> None:
    state.agent_id = str(getattr(agent, "agent_id", "") or state.agent_id)
    if summary:
        state.summary = summary.splitlines()[0][:200]
    session.save(state)


def interview_loop(
    agent: object, state: session.Session, first_prompt: str | None
) -> tuple[int, session.Session | None]:
    if first_prompt is not None:
        code = run_turn(agent, first_prompt)
        persist_agent(state, agent)
        if code != 0:
            return code, None
    while True:
        try:
            line = tui.read_line()
        except EOFError:
            print("입력이 끝났습니다.")
            print("세션: " + state.id)
            print("이어하려면: tdd-interview /resume " + state.id)
            persist_agent(state, agent)
            return 1, None
        stripped = line.strip()
        if stripped == "/help":
            for command, description in tui.SLASH_COMMANDS:
                print(f"{command}  {description}")
            continue
        if stripped == "/resume" or stripped.startswith("/resume "):
            parts = stripped.split()
            all_sessions = "--all" in parts
            items = session.list_sessions()
            picked = pick_session(
                items,
                show_cwd=all_sessions,
                cwd=None if all_sessions else state.cwd,
            )
            if picked is None or picked.id == state.id:
                continue
            persist_agent(state, agent)
            return 0, picked
        if stripped in ("/quit", "종료"):
            code = run_turn(agent, "The user ended the session. Summarize and stop.")
            state.completed = True
            persist_agent(state, agent, summary="종료")
            return (0 if code == 0 else code), None
        code = run_turn(agent, line)
        persist_agent(state, agent)
        if code != 0:
            return code, None


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    parsed = parse_args(list(argv))
    if parsed.help:
        sys.stdout.write(HELP)
        return 0
    if parsed.parse_err:
        print(parsed.err_msg, file=sys.stderr)
        return 1
    if parsed.mode == "install":
        return install_command()

    api_key = require_api_key()
    if api_key is None:
        return 1

    try:
        from cursor_sdk import Agent, CursorAgentError
    except ImportError:
        print("cursor-sdk가 없습니다. tdd-interview install", file=sys.stderr)
        return 1

    from tdd_interview.agents import agent_options

    if parsed.mode == "new":
        cwd = str(Path(parsed.cwd).expanduser().resolve())
        if not Path(cwd).is_dir():
            print("증분 루트가 없습니다: " + cwd, file=sys.stderr)
            return 1
        state = session.create(cwd)
        options = agent_options(api_key, cwd)
        try:
            with Agent.create(options) as agent:
                persist_agent(state, agent)
                code, nxt = interview_loop(agent, state, start_prompt(cwd))
            if nxt is None:
                return code
            state = nxt
        except CursorAgentError as err:
            print(f"기동 실패: {err}", file=sys.stderr)
            return 1

    else:
        found = resolve_resume(parsed)
        if found is None:
            return 1
        state = found

    while True:
        if not state.agent_id:
            print("세션에 agent_id가 없습니다.", file=sys.stderr)
            return 1
        cwd = state.cwd
        if not Path(cwd).is_dir():
            print("증분 루트가 없습니다: " + cwd, file=sys.stderr)
            return 1
        options = agent_options(api_key, cwd)
        try:
            with Agent.resume(state.agent_id, options) as agent:
                persist_agent(state, agent)
                print("세션을 이어서 진행합니다: " + state.id)
                code, nxt = interview_loop(agent, state, None)
        except CursorAgentError as err:
            print(f"기동 실패: {err}", file=sys.stderr)
            return 1
        if nxt is None:
            return code
        state = nxt


if __name__ == "__main__":
    raise SystemExit(main())
