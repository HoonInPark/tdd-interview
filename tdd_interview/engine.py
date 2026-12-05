from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from tdd_interview import session
from tdd_interview import todo


SEND_RETRY_ATTEMPTS = 4
SEND_RETRY_BACKOFF_SEC = 8

HEADLESS_HELP: tuple[tuple[str, str], ...] = (
    ("/todo", "프로젝트 To-do 대시보드 (add/done/undone)"),
    ("/quit", "이 인터뷰를 끝냅니다"),
    ("/help", "명령을 보여 줍니다"),
)


def transcript_root() -> Path:
    home = os.environ.get("HOME") or str(Path.home())
    return Path(home) / ".tdd-interview" / "transcripts"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_transcript(session_id: str) -> list[dict]:
    if not session._safe_id(session_id):
        raise ValueError(f"세션 id가 올바르지 않습니다: {session_id}")
    path = transcript_root() / f"{session_id}.json"
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(raw, list):
        return []
    items: list[dict] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        role = str(row.get("role", ""))
        if role not in ("user", "assistant", "system"):
            continue
        items.append(
            {
                "role": role,
                "text": str(row.get("text", "")),
                "ts": str(row.get("ts", "")),
            }
        )
    return items


def save_transcript(session_id: str, items: list[dict]) -> None:
    if not session._safe_id(session_id):
        raise ValueError(f"세션 id가 올바르지 않습니다: {session_id}")
    root = transcript_root()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{session_id}.json"
    path.write_text(
        json.dumps(items, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def append_transcript(session_id: str, role: str, text: str) -> dict:
    msg = {"role": role, "text": text, "ts": _now_iso()}
    items = load_transcript(session_id)
    items.append(msg)
    save_transcript(session_id, items)
    return msg


def extract_assistant_text(message: object) -> str:
    kind = getattr(message, "type", None)
    if kind != "assistant":
        return ""
    inner = getattr(message, "message", None)
    content = getattr(inner, "content", None) if inner is not None else None
    if not content:
        return ""
    chunks: list[str] = []
    for block in content:
        if getattr(block, "type", None) == "text":
            text = getattr(block, "text", "")
            if text:
                chunks.append(text)
    return "".join(chunks)


def run_turn(agent: object, prompt: str, on_text=None, sleeper=None) -> int:
    from cursor_sdk import AgentBusyError, CursorAgentError

    if sleeper is None:
        sleeper = time.sleep

    last_run_id = ""
    for attempt in range(SEND_RETRY_ATTEMPTS):
        streamed = False
        run_id = ""
        try:
            run = agent.send(prompt)
            agent_id = getattr(agent, "agent_id", "")
            run_id = str(getattr(run, "id", "") or "")
            last_run_id = run_id
            print(f"[tdd-interview] agent={agent_id} run={run_id}", file=sys.stderr)
            for message in run.messages():
                text = extract_assistant_text(message)
                if not text:
                    continue
                streamed = True
                if on_text is not None:
                    on_text(text)
                else:
                    sys.stdout.write(text)
                    sys.stdout.flush()
            result = run.wait()
        except AgentBusyError as err:
            if attempt + 1 >= SEND_RETRY_ATTEMPTS:
                retryable = getattr(err, "is_retryable", False)
                print(
                    f"기동 실패: {err} retryable={retryable}",
                    file=sys.stderr,
                )
                return 1
            delay = SEND_RETRY_BACKOFF_SEC * (2**attempt)
            print(
                f"[tdd-interview] retry AgentBusyError "
                f"agent={getattr(agent, 'agent_id', '')} "
                f"run={last_run_id} attempt={attempt + 1} sleep={delay}s",
                file=sys.stderr,
            )
            sleeper(delay)
            continue
        except CursorAgentError as err:
            retryable = getattr(err, "is_retryable", False)
            print(
                f"기동 실패: {err} retryable={retryable}",
                file=sys.stderr,
            )
            return 1
        status = str(getattr(result, "status", "") or "")
        if status.startswith("RUN_LIFECYCLE_STATUS_"):
            status = status[len("RUN_LIFECYCLE_STATUS_") :].lower()
        else:
            status = status.lower()
        if status == "error":
            fail_id = str(getattr(result, "id", "") or run_id)
            if streamed or attempt + 1 >= SEND_RETRY_ATTEMPTS:
                print(f"실행 실패: {fail_id}", file=sys.stderr)
                return 2
            delay = SEND_RETRY_BACKOFF_SEC * (2**attempt)
            print(
                f"[tdd-interview] retry empty-error "
                f"agent={getattr(agent, 'agent_id', '')} "
                f"run={fail_id} attempt={attempt + 1} sleep={delay}s",
                file=sys.stderr,
            )
            sleeper(delay)
            continue
        if on_text is None:
            sys.stdout.write("\n")
            sys.stdout.flush()
        return 0
    return 1


def start_prompt(
    cwd: str,
    repo_url: str = "",
    starting_ref: str = "",
    board: todo.TodoBoard | None = None,
) -> str:
    from tdd_interview.prompts import SUPERVISOR

    if repo_url:
        workspace = "Cursor cloud VM (clone of " + repo_url
        if starting_ref:
            workspace += " at " + starting_ref
        workspace += "; write only in the clone root)"
    else:
        workspace = "Cursor cloud VM (empty workspace; no git remote; root /agent)"
    extra = (
        " Launch workers with the Task tool using subagent_type exactly "
        "tdd-brief, tdd-test, tdd-green, tdd-refactor. Cloud typically has "
        "no Agent tool. Do not inspect a Task enum and conclude those names "
        "are missing. Always invoke Task with that exact subagent_type. If "
        "Task rejects the type, retry once with the same exact type. If a "
        "prior worker of that name already returned an agent id, resume "
        "that id with Task resume instead of creating a new one. Never "
        "launch explore, implementer, file-investigator, shell, or "
        "computerUse as a substitute. Do not say the names are missing "
        "and stop before a Task invocation. Only after the exact named "
        "type plus one retry / resume have failed, launch Task with "
        "subagent_type generalPurpose as last-resort fallback. The Task "
        "prompt MUST start with that worker's constraints so behavior "
        "matches the named worker. Then say one Korean sentence that the "
        "named type was rejected, so the worker brief was applied via "
        "generalPurpose fallback, and continue the interview. Do not stop "
        "the interview solely because the named type was rejected. If an "
        "Agent tool is actually offered, those same four names may also "
        "be used."
        " A Kent Beck to-do dashboard stays on screen for this project "
        "(open items and completed items). When the list changes, emit a "
        "full ```todo fenced block. Do not narrate the raw fence."
    )
    if board is not None and board.items:
        extra += " Current list:\n" + todo.as_fence(board)
    return (
        SUPERVISOR
        + "\n\n---\n"
        + "You are the worker launcher only, not the interviewer. "
        + "Questions come from the CLI script. Do not invent or ask "
        + "interview questions. Execution workspace is the "
        + workspace
        + ". Relay --cwd "
        + cwd
        + " is identity only (session filter/resume on this host), not a "
        + "writable increment root. Workers must write, compile, test, and "
        + "run only on the VM. Python=pytest, C++=gtest. Launch a worker "
        + "only when this turn names a gate. Do not launch a worker until "
        + "the user has given enough specification. Do not edit files."
        + extra
    )


def uses_cloud_runtime(state: session.Session) -> bool:
    if state.agent_id.startswith("bc-"):
        return True
    return state.runtime == "cloud"


def cloud_options(
    api_key: str,
    state: session.Session,
    repo_url: str = "",
    starting_ref: str = "",
):
    from tdd_interview.agents import agent_options

    return agent_options(
        api_key,
        repo_url=repo_url or state.repo_url,
        starting_ref=starting_ref or state.starting_ref,
        session_id=state.id,
        cwd=state.cwd,
    )


def persist_agent(state: session.Session, agent: object, summary: str = "") -> None:
    state.agent_id = str(getattr(agent, "agent_id", "") or state.agent_id)
    if summary:
        state.summary = summary.splitlines()[0][:200]
    session.save(state)


def load_record(state: session.Session):
    from tdd_interview.script import InterviewRecord

    return InterviewRecord.from_json(state.interview)


def store_record(state: session.Session, record) -> None:
    state.interview = record.to_json()
    if record.increment_goal.strip():
        state.summary = record.increment_goal.splitlines()[0][:200]


def gate_launch_prompt(
    gate: str,
    record,
    cwd: str,
    repo_url: str = "",
    starting_ref: str = "",
    board: todo.TodoBoard | None = None,
) -> str:
    from tdd_interview.script import spec_for_gate

    return (
        start_prompt(cwd, repo_url=repo_url, starting_ref=starting_ref, board=board)
        + "\n\n---\n"
        + "GATE: Launch "
        + gate
        + " now via Task with subagent_type exactly "
        + gate
        + ". Do not ask the user a question. Do not invent tests.\n"
        + "Interview facts:\n"
        + spec_for_gate(record, gate)
    )


def normalize_record(record) -> None:
    from tdd_interview.script import answerable_remaining_ids

    if record.current_id == "first_test" and not (
        record.test_list_done and record.test_list
    ):
        answerable = answerable_remaining_ids(record)
        if "test_list" in record.remaining_ids():
            record.current_id = "test_list"
        elif answerable:
            record.current_id = answerable[0]
        else:
            record.current_id = ""
    elif not record.current_id:
        answerable = answerable_remaining_ids(record)
        if answerable:
            record.current_id = answerable[0]


def persist_state(state: session.Session, record, agent: object, board) -> None:
    store_record(state, record)
    persist_agent(state, agent)
    todo.save_board(board)


def launch_pending_gates(
    agent: object,
    state: session.Session,
    record,
    board,
    on_text,
    on_busy=None,
) -> int:
    from tdd_interview.script import GATE_TEST, mark_gate_fired, pending_gates

    for gate in pending_gates(record):
        prompt = gate_launch_prompt(
            gate,
            record,
            state.cwd,
            repo_url=state.repo_url,
            starting_ref=state.starting_ref,
            board=board,
        )
        if on_busy is not None:
            on_busy(True)
        code = run_turn(agent, prompt, on_text=on_text)
        if on_busy is not None:
            on_busy(False)
        if code != 0:
            persist_state(state, record, agent, board)
            return code
        mark_gate_fired(record, gate)
        persist_state(state, record, agent, board)
        if gate == GATE_TEST:
            return 0
    return 0


@dataclass
class TurnResult:
    messages: list[dict] = field(default_factory=list)
    done: bool = False
    code: int = 0


def _question_text(record) -> str:
    from tdd_interview.script import format_question

    if not record.current_id:
        return ""
    return format_question(record.current_id, extra=record.extra)


def start_session(
    state: session.Session,
    agent: object,
    on_delta=None,
) -> TurnResult:
    from tdd_interview.script import format_question

    board = todo.load_board(state.cwd, state.repo_url)
    record = load_record(state)
    normalize_record(record)

    def on_text(text: str) -> None:
        visible, changed = todo.apply_protocol(board, text)
        if changed:
            todo.save_board(board)
        if visible.strip():
            if on_delta is not None:
                on_delta(visible)
            append_transcript(state.id, "assistant", visible)

    code = launch_pending_gates(agent, state, record, board, on_text)
    if code != 0:
        append_transcript(state.id, "system", "Gate failed.")
        return TurnResult(messages=load_transcript(state.id), done=False, code=code)
    if record.current_id:
        record.mark_asked(record.current_id)
        text = format_question(record.current_id, extra=record.extra)
        persist_state(state, record, agent, board)
        if text:
            items = load_transcript(state.id)
            already = any(
                item.get("role") == "assistant" and item.get("text") == text
                for item in items
            )
            if not already:
                append_transcript(state.id, "assistant", text)
    else:
        persist_state(state, record, agent, board)
    return TurnResult(messages=load_transcript(state.id), done=False, code=0)


def handle_line(
    state: session.Session,
    agent: object,
    line: str,
    *,
    api_key: str = "",
    picker_fn=None,
    on_delta=None,
) -> TurnResult:
    from tdd_interview.script import format_summary

    board = todo.load_board(state.cwd, state.repo_url)
    record = load_record(state)
    normalize_record(record)

    def persist() -> None:
        persist_state(state, record, agent, board)

    def emit(role: str, text: str) -> None:
        if not text:
            return
        append_transcript(state.id, role, text)
        if on_delta is not None and role == "assistant":
            on_delta(text)

    def on_text(text: str) -> None:
        visible, changed = todo.apply_protocol(board, text)
        if changed:
            todo.save_board(board)
        if visible.strip():
            if on_delta is not None:
                on_delta(visible)
            append_transcript(state.id, "assistant", visible)

    stripped = line.strip()

    if stripped == "/help":
        append_transcript(state.id, "user", line)
        lines: list[str] = []
        for command, description in HEADLESS_HELP:
            lines.append(f"{command}  {description}")
        emit("system", "\n".join(lines))
        persist()
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    if stripped == "/tutorial" or stripped.startswith("/tutorial "):
        append_transcript(state.id, "user", line)
        emit("system", "튜토리얼은 CLI에서 /tutorial 로 봅니다.")
        persist()
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    if stripped == "/resume" or stripped.startswith("/resume "):
        append_transcript(state.id, "user", line)
        emit(
            "system",
            "세션 목록에서 이어가려면 /resume 을 쓰세요. "
            "Use /resume to continue from the session list.",
        )
        persist()
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    notice = todo.handle_todo_command(board, stripped)
    if notice is not None:
        append_transcript(state.id, "user", line)
        todo.save_board(board)
        emit("system", notice)
        persist()
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    if stripped in ("/quit", "종료"):
        append_transcript(state.id, "user", line)
        emit("assistant", format_summary(record))
        state.completed = True
        store_record(state, record)
        persist_agent(state, agent, summary="종료")
        todo.save_board(board)
        return TurnResult(messages=load_transcript(state.id), done=True, code=0)

    code = launch_pending_gates(agent, state, record, board, on_text)
    if code != 0:
        append_transcript(state.id, "system", "Gate failed.")
        return TurnResult(messages=load_transcript(state.id), done=False, code=code)

    append_transcript(state.id, "user", line)
    return submit_and_advance(
        state,
        agent,
        record,
        board,
        line,
        api_key=api_key,
        picker_fn=picker_fn,
        on_text=on_text,
        emit=emit,
    )


def submit_and_advance(
    state: session.Session,
    agent: object,
    record,
    board,
    line: str,
    *,
    api_key: str = "",
    picker_fn=None,
    on_text=None,
    on_busy=None,
    emit=None,
) -> TurnResult:
    from tdd_interview.picker import pick_next_question, sequential_pick
    from tdd_interview.script import (
        answerable_remaining_ids,
        format_question,
        submit,
    )

    def persist() -> None:
        persist_state(state, record, agent, board)

    def out(role: str, text: str) -> None:
        if emit is None or not text:
            return
        emit(role, text)

    result = submit(record, line)
    persist()
    if not result.accepted:
        if result.extra:
            out("system", result.extra)
            if record.current_id:
                out(
                    "assistant",
                    format_question(record.current_id, extra=result.extra),
                )
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    code = launch_pending_gates(
        agent,
        state,
        record,
        board,
        on_text,
        on_busy=on_busy,
    )
    if code != 0:
        out("system", "Gate failed.")
        return TurnResult(messages=load_transcript(state.id), done=False, code=code)

    remaining = record.remaining_ids()
    if not remaining:
        record.current_id = ""
        persist()
        out(
            "system",
            "질문 은행의 모든 항목을 받았습니다. /quit 으로 끝낼 수 있습니다.",
        )
        return TurnResult(messages=load_transcript(state.id), done=False, code=0)

    answerable = answerable_remaining_ids(record)
    if picker_fn is not None:
        picked = picker_fn(record, answerable)
    else:
        picked = pick_next_question(record, answerable, api_key)
    next_id = picked.next_id
    if next_id == "first_test" and not (record.test_list_done and record.test_list):
        if "test_list" in remaining:
            next_id = "test_list"
        else:
            next_id = sequential_pick(answerable).next_id
    record.last_pace = picked.pace
    record.current_id = next_id
    persist()
    if record.current_id:
        record.mark_asked(record.current_id)
        out("assistant", format_question(record.current_id, extra=record.extra))
        persist()
    return TurnResult(messages=load_transcript(state.id), done=False, code=0)


# TODO : concurrency design for agent pool / SSE hub / session locks
class AgentPool:
    """In-process agent cache.

    ``get`` may run in a worker thread (web ``asyncio.to_thread``). The
    relay holds ``session_lock`` around that await so ``get`` is only
    called from one thread at a time per session.
    """

    def __init__(self, create_fn, resume_fn) -> None:
        self._agents: dict[str, object] = {}
        self._create_fn = create_fn
        self._resume_fn = resume_fn

    def get(self, state: session.Session, api_key: str) -> object:
        found = self._agents.get(state.id)
        if found is not None:
            return found
        if state.agent_id:
            agent = self._resume_fn(state, api_key)
        else:
            agent = self._create_fn(state, api_key)
        self._agents[state.id] = agent
        return agent


def default_create_agent(state: session.Session, api_key: str) -> object:
    from cursor_sdk import Agent

    options = cloud_options(api_key, state)
    if getattr(options, "local", None) is not None:
        raise RuntimeError("durable interview agent cannot use LocalAgentOptions")
    return Agent.create(options)


def default_resume_agent(state: session.Session, api_key: str) -> object:
    from cursor_sdk import Agent

    options = cloud_options(api_key, state)
    if getattr(options, "local", None) is not None:
        raise RuntimeError("durable interview agent cannot use LocalAgentOptions")
    return Agent.resume(state.agent_id, options)
