from __future__ import annotations

import queue
import sys
import threading
from datetime import datetime, timezone
from typing import Iterable

from prompt_toolkit.completion import Completer, Completion

from tdd_interview.session import Session, same_cwd
from tdd_interview.todo import TodoBoard, board_rows, header_line, render_board

SLASH_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/todo", "프로젝트 To-do 대시보드 (add/done/undone)"),
    ("/tutorial", "켄트 벡 Money 예제를 단계로 봅니다"),
    ("/resume", "저장된 세션을 이어갑니다"),
    ("/quit", "이 인터뷰를 끝냅니다"),
    ("/help", "명령을 보여 줍니다"),
)

TODO_SUBCOMMANDS: tuple[tuple[str, str], ...] = (
    ("/todo add ", "할 일을 추가합니다"),
    ("/todo done ", "항목을 완료로 표시합니다"),
    ("/todo undone ", "완료를 되돌립니다"),
)


def relative_time(iso: str, now: datetime | None = None) -> str:
    if not iso:
        return "?"
    current = now or datetime.now(timezone.utc)
    try:
        stamp = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return iso
    seconds = int((current - stamp).total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 14:
        return f"{days}d ago"
    return stamp.strftime("%Y-%m-%d")


def filter_sessions(
    items: Iterable[Session],
    *,
    cwd: str | None,
    cwd_only: bool,
    active_only: bool,
    sort_updated: bool,
    query: str,
) -> list[Session]:
    needle = query.strip().lower()
    out: list[Session] = []
    for item in items:
        if cwd_only and cwd is not None and not same_cwd(item.cwd, cwd):
            continue
        if active_only and item.completed:
            continue
        if not active_only and not item.completed:
            continue
        hay = " ".join((item.summary, item.id, item.cwd)).lower()
        if needle and needle not in hay:
            continue
        out.append(item)
    key = (lambda s: s.updated_at) if sort_updated else (lambda s: s.created_at or s.updated_at)
    out.sort(key=key, reverse=True)
    return out


def is_tty() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


class SlashCompleter(Completer):
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if not text.startswith("/"):
            return
        prefix = text.lower()
        commands = SLASH_COMMANDS
        if prefix.startswith("/todo"):
            commands = TODO_SUBCOMMANDS + SLASH_COMMANDS
        for command, description in commands:
            if command.startswith(prefix):
                yield Completion(
                    command,
                    start_position=-len(text),
                    display=command.rstrip(),
                    display_meta=description,
                )


def read_line(prompt: str = "› ") -> str:
    if not is_tty():
        sys.stdout.write(prompt)
        sys.stdout.flush()
        return sys.stdin.readline()
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import CompleteStyle

    session = PromptSession(
        completer=SlashCompleter(),
        complete_while_typing=True,
        complete_style=CompleteStyle.COLUMN,
    )
    return session.prompt(prompt)


def pick_session_interactive(
    items: list[Session],
    *,
    cwd: str | None,
    cwd_only: bool = True,
) -> Session | None:
    if not is_tty():
        return None
    from prompt_toolkit.application import Application
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from prompt_toolkit.layout import HSplit, Layout, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.styles import Style

    state = {
        "query": "",
        "cwd_only": cwd_only,
        "active_only": True,
        "sort_updated": True,
        "index": 0,
        "focus": 0,
        "result": None,
    }

    def visible() -> list[Session]:
        return filter_sessions(
            items,
            cwd=cwd,
            cwd_only=state["cwd_only"],
            active_only=state["active_only"],
            sort_updated=state["sort_updated"],
            query=state["query"],
        )

    def clamp() -> None:
        rows = visible()
        if not rows:
            state["index"] = 0
            return
        state["index"] = max(0, min(state["index"], len(rows) - 1))

    def mark(on: bool, label: str) -> str:
        if on:
            return f"[{label}]"
        return label

    def render() -> list[tuple[str, str]]:
        clamp()
        rows = visible()
        out: list[tuple[str, str]] = []
        out.append(("class:title", "Resume a previous session\n"))
        search = state["query"] or "Type to search"
        out.append(("class:search", search + "\n"))
        filters = (
            f"{mark(state['cwd_only'], 'Cwd')}  {mark(not state['cwd_only'], 'All')}   "
            f"{mark(state['active_only'], 'Active')}  {mark(not state['active_only'], 'Archived')}   "
            f"{mark(state['sort_updated'], 'Updated')}  {mark(not state['sort_updated'], 'Created')}\n"
        )
        out.append(("class:filters", filters))
        if not rows:
            out.append(("class:empty", "세션이 없습니다.\n"))
        for i, item in enumerate(rows):
            ago = relative_time(item.updated_at if state["sort_updated"] else item.created_at)
            line = f" {ago:<8} {item.summary}\n"
            style = "class:selected" if i == state["index"] else "class:row"
            prefix = ">" if i == state["index"] else " "
            out.append((style, prefix + line))
        pos = (state["index"] + 1) if rows else 0
        out.append(("class:status", f"\n{pos} / {len(rows)} • 100%\n"))
        out.append((
            "class:help",
            "enter resume   tab filter   esc exit   ↑/↓ browse",
        ))
        return out

    bindings = KeyBindings()

    @bindings.add("up")
    def _up(event) -> None:
        if state["index"] > 0:
            state["index"] -= 1

    @bindings.add("down")
    def _down(event) -> None:
        rows = visible()
        if state["index"] + 1 < len(rows):
            state["index"] += 1

    @bindings.add("enter")
    def _enter(event) -> None:
        rows = visible()
        if not rows:
            return
        state["result"] = rows[state["index"]]
        event.app.exit()

    @bindings.add("escape")
    @bindings.add("c-c")
    def _cancel(event) -> None:
        state["result"] = None
        event.app.exit()

    @bindings.add("tab")
    def _tab(event) -> None:
        state["focus"] = (state["focus"] + 1) % 3
        if state["focus"] == 0:
            state["cwd_only"] = not state["cwd_only"]
        elif state["focus"] == 1:
            state["active_only"] = not state["active_only"]
        else:
            state["sort_updated"] = not state["sort_updated"]
        state["index"] = 0

    @bindings.add("backspace")
    def _backspace(event) -> None:
        state["query"] = state["query"][:-1]
        state["index"] = 0

    @bindings.add(Keys.Any)
    def _type(event) -> None:
        data = event.data
        if data and len(data) == 1 and data.isprintable() and data not in "\t\r\n":
            state["query"] += data
            state["index"] = 0

    control = FormattedTextControl(render, focusable=True)
    app = Application(
        layout=Layout(HSplit([Window(content=control)])),
        key_bindings=bindings,
        full_screen=False,
        style=Style.from_dict({
            "title": "fg:ansiblue bold",
            "search": "fg:ansigray",
            "filters": "fg:ansiyellow",
            "selected": "bg:ansicyan fg:black",
            "row": "",
            "empty": "fg:ansigray",
            "status": "fg:ansigray",
            "help": "fg:ansigray",
        }),
    )
    app.run()
    return state["result"]


INTERVIEW_STYLE = {
    "todo-title": "fg:ansiblue bold",
    "todo-rule": "fg:ansigray",
    "todo-open-header": "fg:ansiyellow bold",
    "todo-done-header": "fg:ansigreen bold",
    "todo-open": "",
    "todo-done": "fg:ansigray",
    "todo-empty": "fg:ansigray italic",
    "conv-user": "fg:ansicyan",
    "conv-assistant": "",
    "conv-system": "fg:ansiyellow",
    "status": "fg:ansigray",
    "prompt": "fg:ansicyan bold",
}


class InterviewUI:
    """Kent Beck to-do dashboard pinned above the live interview."""

    def __init__(self, board: TodoBoard, label: str):
        self.board = board
        self.label = label
        self.conversation: list[tuple[str, str]] = []
        self.busy = False
        self.live = is_tty()
        self.closed = False
        self.queue: queue.Queue[str | None] = queue.Queue()
        self.app = None
        self.thread: threading.Thread | None = None
        self.buffer = None

    def __enter__(self) -> "InterviewUI":
        if self.live:
            self._start()
        else:
            sys.stdout.write(render_board(self.board, self.label) + "\n")
            sys.stdout.flush()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close(final=True)

    def _build_app(self, *, input=None, output=None):
        from prompt_toolkit.application import Application
        from prompt_toolkit.buffer import Buffer
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.layout import HSplit, Layout, VSplit, Window
        from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
        from prompt_toolkit.layout.dimension import Dimension
        from prompt_toolkit.styles import Style

        self.buffer = Buffer(
            completer=SlashCompleter(),
            complete_while_typing=True,
            multiline=False,
        )
        bindings = KeyBindings()

        @bindings.add("enter")
        def _enter(event) -> None:
            if self.busy:
                return
            text = event.app.current_buffer.text
            event.app.current_buffer.reset()
            self.queue.put(text)

        @bindings.add("c-c")
        @bindings.add("c-d")
        def _eof(event) -> None:
            self.queue.put(None)
            event.app.exit()

        @bindings.add("c-l")
        def _refresh(event) -> None:
            event.app.invalidate()

        todo_window = Window(
            content=FormattedTextControl(self._todo_fragments),
            height=lambda: Dimension(
                min=4,
                max=16,
                preferred=min(16, 2 + len(board_rows(self.board))),
            ),
            wrap_lines=True,
            dont_extend_height=True,
        )
        conv_window = Window(
            content=FormattedTextControl(self._conversation_fragments),
            wrap_lines=True,
            get_vertical_scroll=lambda _window: 10**9,
        )
        status_window = Window(
            content=FormattedTextControl(self._status_fragments),
            height=1,
        )
        input_window = Window(
            content=BufferControl(buffer=self.buffer, focusable=True),
            height=1,
        )
        prompt_row = VSplit(
            [
                Window(
                    content=FormattedTextControl(
                        lambda: [("class:prompt", "› ")]
                    ),
                    width=2,
                    dont_extend_width=True,
                ),
                input_window,
            ],
            height=1,
        )
        root = HSplit(
            [
                todo_window,
                Window(height=1, char="─", style="class:todo-rule"),
                conv_window,
                Window(height=1, char="─", style="class:todo-rule"),
                status_window,
                prompt_row,
            ]
        )
        kwargs = {
            "layout": Layout(root, focused_element=input_window),
            "key_bindings": bindings,
            "full_screen": True,
            "mouse_support": False,
            "style": Style.from_dict(INTERVIEW_STYLE),
        }
        if input is not None:
            kwargs["input"] = input
        if output is not None:
            kwargs["output"] = output
        return Application(**kwargs)

    def _start(self) -> None:
        self.closed = False
        self.queue = queue.Queue()
        self.app = self._build_app()
        self.thread = threading.Thread(
            target=self.app.run,
            name="tdd-todo-dashboard",
            daemon=True,
        )
        self.thread.start()

    def _todo_fragments(self) -> list[tuple[str, str]]:
        title = header_line(self.board, self.label)
        out: list[tuple[str, str]] = [
            ("class:todo-title", title + "\n"),
            ("class:todo-rule", "─" * min(72, max(24, len(title))) + "\n"),
        ]
        styles = {
            "open_header": "class:todo-open-header",
            "done_header": "class:todo-done-header",
            "open": "class:todo-open",
            "done": "class:todo-done",
            "empty": "class:todo-empty",
        }
        for kind, text in board_rows(self.board):
            out.append((styles[kind], text + "\n"))
        return out

    def _conversation_fragments(self) -> list[tuple[str, str]]:
        if not self.conversation:
            return [
                (
                    "class:conv-system",
                    "켄트 벡 To-do 대시보드가 위에 고정되어 있습니다. "
                    "테스트 명세를 쓰거나 /todo add 로 항목을 넣으세요.\n",
                )
            ]
        styles = {
            "user": "class:conv-user",
            "system": "class:conv-system",
            "assistant": "class:conv-assistant",
        }
        prefixes = {"user": "› ", "system": "· "}
        out: list[tuple[str, str]] = []
        for role, text in self.conversation:
            prefix = prefixes.get(role, "")
            out.append((styles.get(role, "class:conv-assistant"), prefix + text.rstrip() + "\n\n"))
        return out

    def _status_fragments(self) -> list[tuple[str, str]]:
        if self.busy:
            msg = "실행 중…  To-do 대시보드는 위에 고정되어 있습니다"
        else:
            msg = "enter 전송  ·  /todo add  ·  /todo done  ·  /resume  ·  /tutorial  ·  /quit"
        return [("class:status", msg)]

    def close(self, final: bool = False) -> None:
        if self.app is not None:
            try:
                self.app.exit()
            except Exception:
                pass
            if self.thread is not None:
                self.thread.join(timeout=2)
            self.app = None
            self.thread = None
        already = self.closed
        self.closed = True
        if final and self.live and not already:
            sys.stdout.write("\n" + render_board(self.board, self.label) + "\n")
            sys.stdout.flush()

    def reopen(self) -> None:
        if self.live:
            self._start()

    def refresh(self) -> None:
        if self.live and self.app is not None:
            self.app.invalidate()
        elif not self.live:
            sys.stdout.write("\n" + render_board(self.board, self.label) + "\n")
            sys.stdout.flush()

    def print_assistant(self, text: str) -> None:
        if not text:
            return
        self.conversation.append(("assistant", text))
        if self.live and self.app is not None:
            self.app.invalidate()
            return
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")
        sys.stdout.flush()

    def print_system(self, text: str) -> None:
        if not text:
            return
        self.conversation.append(("system", text))
        if self.live and self.app is not None:
            self.app.invalidate()
            return
        print(text)

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        if self.live and self.app is not None:
            self.app.invalidate()

    def read_line(self) -> str:
        if not self.live:
            sys.stdout.write("\n" + render_board(self.board, self.label) + "\n")
            sys.stdout.flush()
            return read_line()
        line = self.queue.get()
        if line is None:
            raise EOFError
        if line.strip():
            self.conversation.append(("user", line))
            if self.app is not None:
                self.app.invalidate()
        return line
