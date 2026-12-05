from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from tdd_interview import auth
from tdd_interview import session
from tdd_interview import todo
from tdd_interview import tutorial
from tdd_interview import tui
from tdd_interview.engine import (
    SEND_RETRY_ATTEMPTS,
    SEND_RETRY_BACKOFF_SEC,
    cloud_options,
    extract_assistant_text,
    launch_pending_gates,
    normalize_record,
    persist_agent,
    persist_state,
    run_turn,
    start_prompt,
    submit_and_advance,
    uses_cloud_runtime,
)
from tdd_interview.engine import load_record as _load_record
from tdd_interview.engine import store_record as _store_record


HELP = """사용법: tdd-interview [--cwd PATH]
       tdd-interview /resume
       tdd-interview /resume --last
       tdd-interview /resume --all
       tdd-interview /resume <id>
       tdd-interview login
       tdd-interview logout
       tdd-interview status
       tdd-interview install
       tdd-interview serve [--host HOST] [--port PORT]
       tdd-interview remote [args]
  --cwd PATH     중계기에서 세션을 구분하는 경로. 실행은 클라우드 VM. 기본은 현재 디렉터리.
  /resume        현재 디렉터리 세션 목록에서 이어갑니다 (Codex/Claude와 동일).
  /resume --last 현재 디렉터리에서 가장 최근 세션을 이어갑니다.
  /resume --all  모든 디렉터리 세션을 보여 줍니다.
  /resume <id>   해당 세션(또는 고유 접두사). 현재 디렉터리를 먼저 보고,
                 없으면 전역에서 하나일 때만 고릅니다.
  /todo          프로젝트 To-do 대시보드. add/done/undone 으로 고칩니다.
  /tutorial      인터뷰에서 켄트 벡 Money 예제를 단계로 봅니다.
  login          브라우저에서 Cursor 계정으로 로그인합니다.
  logout         저장된 SDK 로그인을 지웁니다.
  status         로그인 상태를 봅니다.
  install        PATH에 tdd-interview를 넣습니다 (어디서든 실행).
  serve          중계 HTTP API를 켭니다. 기본은 127.0.0.1:8765.
  --host HOST    serve 바인드 주소. 기본 127.0.0.1. 0.0.0.0 이 기본이 아닙니다.
  --port PORT    serve 포트. 기본 8765.
  remote         tmux 헬퍼 tdd-remote 를 실행합니다.
  --help         이 도움말을 출력합니다.
세션은 ~/.tdd-interview/sessions/ 에 저장됩니다.
To-do 대시보드는 프로젝트(git remote, 없으면 cwd) 단위로
~/.tdd-interview/todos/ 에 남고, 인터뷰 화면에 항상 고정됩니다.
인증: tdd-interview login (권장) 또는 CURSOR_API_KEY.
CLI에 아이디/비밀번호를 넣는 방식은 공식 지원이 아닙니다.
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
    host: str = "127.0.0.1"
    port: int = 8765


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
        if arg == "--host":
            if i + 1 >= len(argv):
                parsed.parse_err = True
                parsed.err_msg = "--host 주소가 없습니다."
                return parsed
            i += 1
            parsed.host = argv[i]
            if not parsed.host:
                parsed.parse_err = True
                parsed.err_msg = "--host 주소가 비어 있습니다."
                return parsed
            i += 1
            continue
        if arg == "--port":
            if i + 1 >= len(argv):
                parsed.parse_err = True
                parsed.err_msg = "--port 값이 없습니다."
                return parsed
            i += 1
            raw_port = argv[i]
            try:
                parsed.port = int(raw_port)
            except ValueError:
                parsed.parse_err = True
                parsed.err_msg = "--port 가 올바르지 않습니다."
                return parsed
            if parsed.port < 1 or parsed.port > 65535:
                parsed.parse_err = True
                parsed.err_msg = "--port 범위는 1-65535 입니다."
                return parsed
            i += 1
            continue
        if not saw_resume and arg == "serve":
            parsed.mode = "serve"
            i += 1
            continue
        if not saw_resume and arg == "install":
            parsed.mode = "install"
            i += 1
            continue
        if not saw_resume and arg == "login":
            parsed.mode = "login"
            i += 1
            continue
        if not saw_resume and arg == "logout":
            parsed.mode = "logout"
            i += 1
            continue
        if not saw_resume and arg in ("status", "whoami"):
            parsed.mode = "status"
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


def exec_remote(remote_args: list[str]) -> int:
    import shutil

    helper = shutil.which("tdd-remote")
    if helper is None:
        root = repo_root()
        if root is not None:
            candidate = root / "scripts" / "tdd-remote.sh"
            if candidate.is_file():
                helper = str(candidate)
    if helper is None:
        print(
            "tdd-remote 헬퍼가 없습니다. scripts/tdd-remote.sh 를 "
            "~/.local/bin/tdd-remote 로 연결하세요.",
            file=sys.stderr,
        )
        return 1
    os.execv(helper, [helper, *remote_args])
    return 1


def require_api_key() -> str | None:
    key = auth.resolve_api_key()
    if key:
        return key
    if tui.is_tty():
        print("Cursor 로그인이 필요합니다.", file=sys.stderr)
        if auth.login() != 0:
            return None
        key = auth.resolve_api_key()
        if key:
            return key
        print("로그인 후에도 인증을 읽지 못했습니다.", file=sys.stderr)
        return None
    print(
        "인증이 없습니다. tdd-interview login 을 실행하거나 "
        "CURSOR_API_KEY 를 설정하세요.",
        file=sys.stderr,
    )
    return None


def interview_loop(
    agent: object,
    state: session.Session,
    first_prompt: str | None = None,
    *,
    api_key: str = "",
    picker_fn=None,
) -> tuple[int, session.Session | None]:
    from tdd_interview.script import format_question, format_summary

    del first_prompt
    board = todo.load_board(state.cwd, state.repo_url)
    label = todo.project_label(state.cwd, state.repo_url)
    record = _load_record(state)
    normalize_record(record)

    with tui.InterviewUI(board, label) as ui:
        def persist() -> None:
            persist_state(state, record, agent, board)

        def on_text(text: str) -> None:
            visible, changed = todo.apply_protocol(board, text)
            if changed:
                todo.save_board(board)
                ui.refresh()
            if visible.strip():
                ui.print_assistant(visible)

        def emit(role: str, text: str) -> None:
            if not text:
                return
            if role == "assistant":
                ui.print_assistant(text)
            elif role == "system":
                ui.print_system(text)

        if record.current_id:
            record.mark_asked(record.current_id)
            ui.print_assistant(format_question(record.current_id, extra=record.extra))
        persist()
        code = launch_pending_gates(
            agent,
            state,
            record,
            board,
            on_text,
            on_busy=ui.set_busy,
        )
        if code != 0:
            return code, None
        while True:
            try:
                line = ui.read_line()
            except EOFError:
                print("입력이 끝났습니다.")
                print("세션: " + state.id)
                print("이어하려면: tdd-interview /resume " + state.id)
                persist()
                return 1, None
            stripped = line.strip()
            if stripped == "/help":
                for command, description in tui.SLASH_COMMANDS:
                    ui.print_system(f"{command}  {description}")
                continue
            if stripped == "/tutorial":
                ui.close()
                try:
                    tutorial.run_tutorial()
                finally:
                    ui.reopen()
                continue
            notice = todo.handle_todo_command(board, stripped)
            if notice is not None:
                todo.save_board(board)
                ui.refresh()
                ui.print_system(notice)
                continue
            if stripped == "/resume" or stripped.startswith("/resume "):
                persist()
                ui.close()
                parts = stripped.split()
                all_sessions = "--all" in parts
                items = session.list_sessions()
                picked = pick_session(
                    items,
                    show_cwd=all_sessions,
                    cwd=None if all_sessions else state.cwd,
                )
                if picked is None or picked.id == state.id:
                    ui.reopen()
                    continue
                return 0, picked
            if stripped in ("/quit", "종료"):
                ui.print_assistant(format_summary(record))
                state.completed = True
                _store_record(state, record)
                persist_agent(state, agent, summary="종료")
                todo.save_board(board)
                return 0, None
            result = submit_and_advance(
                state,
                agent,
                record,
                board,
                line,
                api_key=api_key,
                picker_fn=picker_fn,
                on_text=on_text,
                on_busy=ui.set_busy,
                emit=emit,
            )
            if result.code != 0:
                return result.code, None


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "remote":
        return exec_remote(list(argv[1:]))
    parsed = parse_args(list(argv))
    if parsed.help:
        sys.stdout.write(HELP)
        return 0
    if parsed.parse_err:
        print(parsed.err_msg, file=sys.stderr)
        return 1
    if parsed.mode == "install":
        return install_command()
    if parsed.mode == "login":
        return auth.login()
    if parsed.mode == "logout":
        return auth.logout()
    if parsed.mode == "status":
        return auth.print_status()
    if parsed.mode == "serve":
        from tdd_interview.web.app import run_serve

        return run_serve(host=parsed.host, port=parsed.port)

    api_key = require_api_key()
    if api_key is None:
        return 1

    try:
        from cursor_sdk import Agent, CursorAgentError
    except ImportError:
        print("cursor-sdk가 없습니다. tdd-interview install", file=sys.stderr)
        return 1

    from tdd_interview.agents import repo_create_hint, resolve_repo

    if parsed.mode == "new":
        cwd = str(Path(parsed.cwd).expanduser().resolve())
        if not Path(cwd).is_dir():
            print("증분 루트가 없습니다: " + cwd, file=sys.stderr)
            return 1
        repo_url, starting_ref = resolve_repo(cwd)
        state = session.create(
            cwd,
            repo_url=repo_url,
            starting_ref=starting_ref,
            runtime="cloud",
        )
        options = cloud_options(
            api_key,
            state,
            repo_url=repo_url,
            starting_ref=starting_ref,
        )
        try:
            with Agent.create(options) as agent:
                persist_agent(state, agent)
                code, nxt = interview_loop(
                    agent,
                    state,
                    None,
                    api_key=api_key,
                )
            if nxt is None:
                return code
            state = nxt
        except CursorAgentError as err:
            print(f"기동 실패: {err}", file=sys.stderr)
            if repo_url:
                hint = repo_create_hint(api_key, repo_url)
                if hint:
                    print(hint, file=sys.stderr)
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
        if not uses_cloud_runtime(state):
            print(
                "이 중계기에서는 로컬 실행이 꺼져 있습니다. 새 인터뷰를 시작하세요.",
                file=sys.stderr,
            )
            return 1
        cwd = state.cwd
        if not Path(cwd).is_dir():
            print("증분 루트가 없습니다: " + cwd, file=sys.stderr)
            return 1
        options = cloud_options(api_key, state)
        try:
            with Agent.resume(state.agent_id, options) as agent:
                persist_agent(state, agent)
                print("세션을 이어서 진행합니다: " + state.id)
                code, nxt = interview_loop(agent, state, None, api_key=api_key)
        except CursorAgentError as err:
            print(f"기동 실패: {err}", file=sys.stderr)
            return 1
        if nxt is None:
            return code
        state = nxt


if __name__ == "__main__":
    raise SystemExit(main())
