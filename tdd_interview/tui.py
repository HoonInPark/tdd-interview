from __future__ import annotations

import sys
from datetime import datetime, timezone
from typing import Iterable

from prompt_toolkit.completion import Completer, Completion

from tdd_interview.session import Session, same_cwd

SLASH_COMMANDS: tuple[tuple[str, str], ...] = (
    ("/resume", "저장된 세션을 이어갑니다"),
    ("/quit", "이 인터뷰를 끝냅니다"),
    ("/help", "명령을 보여 줍니다"),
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
        for command, description in SLASH_COMMANDS:
            if command.startswith(prefix):
                yield Completion(
                    command,
                    start_position=-len(text),
                    display=command,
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
