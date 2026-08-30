"""Kent Beck Part I Money example — in-interview /tutorial viewer."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from importlib import resources

from tdd_interview import tui


STEPS_RESOURCE = "beck_tutorial_steps.json"
PHASE_LABELS = {
    "red": "빨강",
    "green": "초록",
    "refactor": "리팩터",
    "todo": "할 일",
}
PHASE_STYLES = {
    "red": "class:phase-red",
    "green": "class:phase-green",
    "refactor": "class:phase-refactor",
    "todo": "class:phase-todo",
}
TEST_NAME_RE = re.compile(r"\bvoid\s+(test\w+)\s*\(")
TYPE_RE = re.compile(r"\b(?:abstract\s+)?(?:class|interface)\s+(\w+)")
METHOD_NAME_RE = re.compile(r"(\w+)\s*\(")

TUTORIAL_STYLE = {
    "title": "fg:ansiblue bold",
    "phase-red": "fg:ansired bold",
    "phase-green": "fg:ansigreen bold",
    "phase-refactor": "fg:ansiyellow bold",
    "phase-todo": "fg:ansicyan bold",
    "rule": "fg:ansigray",
    "section": "fg:ansigray bold",
    "todo-open": "",
    "todo-done": "fg:ansigray",
    "code": "",
    "code-new": "fg:ansicyan bold",
    "result-red": "fg:ansired bold",
    "result-green": "fg:ansigreen bold",
    "result": "fg:ansiyellow",
    "note": "fg:ansigray italic",
    "explain": "",
    "highlight": "fg:ansiyellow italic",
    "help": "fg:ansigray",
}


@dataclass(frozen=True)
class CodeBlock:
    kind: str
    text: str


@dataclass(frozen=True)
class TodoSnapshot:
    text: str
    done: bool


@dataclass(frozen=True)
class TutorialStep:
    id: str
    title: str
    phase: str
    todos: tuple[TodoSnapshot, ...]
    code: tuple[CodeBlock, ...]
    explain: tuple[str, ...]
    highlight: str = ""


def parse_steps(data: list) -> tuple[TutorialStep, ...]:
    steps: list[TutorialStep] = []
    for item in data:
        todos = tuple(
            TodoSnapshot(text=str(row["text"]), done=bool(row.get("done", False)))
            for row in item.get("todos", [])
        )
        code = tuple(
            CodeBlock(kind=str(row["kind"]), text=str(row.get("text", "")))
            for row in item.get("code", [])
        )
        explain = tuple(str(line) for line in item.get("explain", []))
        steps.append(
            TutorialStep(
                id=str(item["id"]),
                title=str(item["title"]),
                phase=str(item.get("phase", "todo")),
                todos=todos,
                code=code,
                explain=explain,
                highlight=str(item.get("highlight", "")),
            )
        )
    return tuple(steps)


def load_steps() -> tuple[TutorialStep, ...]:
    raw = (
        resources.files("tdd_interview")
        .joinpath(STEPS_RESOURCE)
        .read_text(encoding="utf-8")
    )
    return parse_steps(json.loads(raw))


def next_index(index: int, count: int) -> int:
    if count <= 0:
        return 0
    if index >= count - 1:
        return count - 1
    if index < 0:
        return 0
    return index + 1


def prev_index(index: int) -> int:
    if index <= 0:
        return 0
    return index - 1


def step_index(steps: tuple[TutorialStep, ...], step_id: str) -> int:
    for i, step in enumerate(steps):
        if step.id == step_id:
            return i
    raise KeyError(step_id)


def _test_names(text: str) -> list[str]:
    return TEST_NAME_RE.findall(text)


def _type_names(text: str) -> list[str]:
    return TYPE_RE.findall(text)


def _method_key(text: str) -> str:
    match = METHOD_NAME_RE.search(text)
    if match is None:
        return text[:32]
    return match.group(1)


def _defines_method(text: str, name: str) -> bool:
    return re.search(r"\b" + re.escape(name) + r"\s*\(", text) is not None


def cumulative_code(
    steps: tuple[TutorialStep, ...], index: int
) -> list[tuple[str, str, bool]]:
    """TEST + IMPL from step 0 through index.

    Latest version of each test method and type wins. Standalone method
    snippets stay until a later type block defines the same name.
    is_new is True for fragments last written on the current step.
    """
    if not steps:
        return []
    if index < 0:
        index = 0
    if index >= len(steps):
        index = len(steps) - 1

    tests: dict[str, tuple[str, int]] = {}
    type_blocks: list[tuple[set[str], str, int]] = []
    methods: dict[str, tuple[str, int]] = {}

    for i in range(index + 1):
        for block in steps[i].code:
            if block.kind == "TEST":
                names = _test_names(block.text)
                if names:
                    tests[names[0]] = (block.text, i)
                else:
                    tests[f"_note_{i}"] = (block.text, i)
                continue
            if block.kind != "IMPL":
                continue
            names = _type_names(block.text)
            if names:
                name_set = set(names)
                kept: list[tuple[set[str], str, int]] = []
                for existing_names, existing_text, existing_i in type_blocks:
                    if existing_names.isdisjoint(name_set):
                        kept.append((existing_names, existing_text, existing_i))
                type_blocks = kept
                type_blocks.append((name_set, block.text, i))
                continue
            methods[_method_key(block.text)] = (block.text, i)

    kept_methods: dict[str, tuple[str, int]] = {}
    for name, payload in methods.items():
        text, written = payload
        absorbed = False
        for _names, type_text, type_i in type_blocks:
            if type_i >= written and _defines_method(type_text, name):
                absorbed = True
                break
        if not absorbed:
            kept_methods[name] = payload

    out: list[tuple[str, str, bool]] = []
    for text, written in tests.values():
        out.append(("TEST", text, written == index))
    for _names, text, written in type_blocks:
        out.append(("IMPL", text, written == index))
    for text, written in kept_methods.values():
        out.append(("IMPL", text, written == index))
    return out


def current_result(step: TutorialStep) -> str:
    for block in step.code:
        if block.kind == "RESULT":
            return block.text
    return ""


def current_note(step: TutorialStep) -> str:
    for block in step.code:
        if block.kind == "NOTE":
            return block.text
    return ""


def result_style(text: str) -> str:
    upper = text.upper()
    if "GREEN" in upper:
        return "class:result-green"
    if "RED" in upper:
        return "class:result-red"
    return "class:result"


def render_plaintext(steps: tuple[TutorialStep, ...], index: int = 0) -> str:
    if not steps:
        return "튜토리얼 단계가 없습니다.\n"
    if index < 0:
        index = 0
    if index >= len(steps):
        index = len(steps) - 1
    step = steps[index]
    phase = PHASE_LABELS.get(step.phase, step.phase)
    lines = [
        f"켄트 벡 Money 예제  ·  {phase}  ·  {index + 1} / {len(steps)}",
        step.title,
        "",
        "To-do",
    ]
    if not step.todos:
        lines.append("(없음)")
    for item in step.todos:
        mark = "[x]" if item.done else "[ ]"
        lines.append(f"{mark} {item.text}")
    lines.extend(["", "Code"])
    fragments = cumulative_code(steps, index)
    if not fragments:
        note = current_note(step)
        if note:
            lines.append(note)
        else:
            lines.append("(코드 없음)")
    for kind, text, is_new in fragments:
        tag = f"{kind}  ·  이번 단계" if is_new else kind
        lines.append(f"-- {tag} --")
        lines.append(text.rstrip())
        lines.append("")
    result = current_result(step)
    if result:
        lines.append(result)
    lines.extend(["", "설명"])
    lines.extend(list(step.explain))
    if step.highlight:
        lines.append("")
        lines.append(step.highlight)
    return "\n".join(lines).rstrip() + "\n"


class TutorialViewer:
    def __init__(self, steps: tuple[TutorialStep, ...] | None = None):
        self.steps = steps if steps is not None else load_steps()
        self.index = 0

    def current(self) -> TutorialStep:
        if not self.steps:
            return TutorialStep(
                id="",
                title="",
                phase="todo",
                todos=(),
                code=(),
                explain=(),
            )
        return self.steps[self.index]

    def go_next(self) -> None:
        self.index = next_index(self.index, len(self.steps))

    def go_prev(self) -> None:
        self.index = prev_index(self.index)

    def header_fragments(self) -> list[tuple[str, str]]:
        step = self.current()
        phase = PHASE_LABELS.get(step.phase, step.phase)
        style = PHASE_STYLES.get(step.phase, "class:phase-todo")
        total = len(self.steps)
        pos = (self.index + 1) if total else 0
        return [
            ("class:title", "켄트 벡 Money 예제  ·  "),
            (style, phase),
            ("class:title", f"  ·  {pos} / {total}\n"),
            (style, step.title + "\n"),
        ]

    def todo_fragments(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = [("class:section", "To-do\n")]
        step = self.current()
        if not step.todos:
            out.append(("class:note", "(없음)\n"))
            return out
        for item in step.todos:
            mark = "[x]" if item.done else "[ ]"
            style = "class:todo-done" if item.done else "class:todo-open"
            out.append((style, f"{mark} {item.text}\n"))
        return out

    def code_fragments(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = [("class:section", "Code\n")]
        step = self.current()
        fragments = cumulative_code(self.steps, self.index)
        if not fragments:
            note = current_note(step)
            if note:
                out.append(("class:note", note.rstrip() + "\n"))
            else:
                out.append(("class:note", "(코드 없음)\n"))
        for kind, text, is_new in fragments:
            style = "class:code-new" if is_new else "class:code"
            label = f"{kind}  ·  이번 단계" if is_new else kind
            out.append((style, f"-- {label} --\n"))
            out.append((style, text.rstrip() + "\n\n"))
        result = current_result(step)
        if result:
            out.append((result_style(result), result.rstrip() + "\n"))
        return out

    def explain_fragments(self) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = [("class:section", "설명\n")]
        step = self.current()
        for line in step.explain:
            out.append(("class:explain", line + "\n"))
        if step.highlight:
            out.append(("class:highlight", "\n" + step.highlight + "\n"))
        return out

    def help_fragments(self) -> list[tuple[str, str]]:
        return [
            (
                "class:help",
                "→/l 다음  ·  ←/h 이전  ·  esc/q 인터뷰로",
            )
        ]

    def _todo_dimension(self):
        from prompt_toolkit.layout.dimension import Dimension

        return Dimension(min=3, max=14, preferred=max(2, 1 + len(self.current().todos)))

    def _explain_dimension(self):
        from prompt_toolkit.layout.dimension import Dimension

        return Dimension(
            min=3,
            max=10,
            preferred=max(3, 2 + len(self.current().explain)),
        )

    def _build_app(self, input=None, output=None):
        from prompt_toolkit.application import Application
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.layout import HSplit, Layout, Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.styles import Style

        bindings = KeyBindings()

        @bindings.add("right")
        @bindings.add("l")
        def _next(event) -> None:
            self.go_next()
            event.app.invalidate()

        @bindings.add("left")
        @bindings.add("h")
        def _prev(event) -> None:
            self.go_prev()
            event.app.invalidate()

        @bindings.add("escape")
        @bindings.add("q")
        @bindings.add("c-c")
        def _exit(event) -> None:
            event.app.exit()

        header = Window(
            content=FormattedTextControl(self.header_fragments),
            height=2,
            dont_extend_height=True,
        )
        todo_window = Window(
            content=FormattedTextControl(self.todo_fragments),
            height=self._todo_dimension,
            wrap_lines=True,
            dont_extend_height=True,
        )
        code_window = Window(
            content=FormattedTextControl(self.code_fragments),
            wrap_lines=True,
        )
        explain_window = Window(
            content=FormattedTextControl(self.explain_fragments),
            height=self._explain_dimension,
            wrap_lines=True,
            dont_extend_height=True,
        )
        help_window = Window(
            content=FormattedTextControl(self.help_fragments),
            height=1,
        )
        root = HSplit(
            [
                header,
                Window(height=1, char="─", style="class:rule"),
                todo_window,
                Window(height=1, char="─", style="class:rule"),
                code_window,
                Window(height=1, char="─", style="class:rule"),
                explain_window,
                help_window,
            ]
        )
        kwargs = {
            "layout": Layout(root),
            "key_bindings": bindings,
            "full_screen": True,
            "mouse_support": False,
            "style": Style.from_dict(TUTORIAL_STYLE),
        }
        if input is not None:
            kwargs["input"] = input
        if output is not None:
            kwargs["output"] = output
        return Application(**kwargs)


def run_tutorial(steps: tuple[TutorialStep, ...] | None = None) -> None:
    viewer = TutorialViewer(steps)
    if not tui.is_tty():
        sys.stdout.write(render_plaintext(viewer.steps, 0))
        sys.stdout.flush()
        return
    app = viewer._build_app()
    app.run()
