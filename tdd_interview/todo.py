from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


FENCE_RE = re.compile(r"```todo[^\n]*\n(.*?)```", re.DOTALL | re.IGNORECASE)
TAG_RE = re.compile(r"\[\[todo:([+xX~-])\s*(.+?)\]\]")
SNAPSHOT_LINE_RE = re.compile(
    r"^(?:[-*]\s*)?(?:\[([ xX])\]|([✔✓•]))\s*(.+)$"
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_repo(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    if url.startswith("git@") and ":" in url:
        host_path = url[len("git@") :]
        host, path = host_path.split(":", 1)
        url = "https://" + host + "/" + path
    elif url.startswith("ssh://"):
        rest = url[len("ssh://") :]
        if rest.startswith("git@"):
            rest = rest[len("git@") :]
        elif "@" in rest:
            rest = rest.split("@", 1)[1]
        url = "https://" + rest
    if url.endswith(".git"):
        url = url[: -len(".git")]
    return url.rstrip("/")


def project_id(cwd: str, repo_url: str = "") -> str:
    repo = _normalize_repo(repo_url)
    if repo:
        return "repo:" + repo
    return "cwd:" + str(Path(cwd).expanduser().resolve())


def project_label(cwd: str, repo_url: str = "") -> str:
    repo = _normalize_repo(repo_url)
    if repo:
        return repo.rsplit("/", 1)[-1] or repo
    resolved = Path(cwd).expanduser()
    try:
        resolved = resolved.resolve()
    except OSError:
        pass
    return resolved.name or str(resolved)


def todo_root() -> Path:
    home = os.environ.get("HOME") or str(Path.home())
    return Path(home) / ".tdd-interview" / "todos"


def _slug(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


@dataclass
class TodoItem:
    id: str
    text: str
    done: bool = False
    created_at: str = ""
    done_at: str = ""

    def to_json(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "done": self.done,
            "created_at": self.created_at,
            "done_at": self.done_at,
        }

    @staticmethod
    def from_json(data: dict) -> "TodoItem":
        return TodoItem(
            id=str(data.get("id") or secrets.token_hex(3)),
            text=str(data.get("text", "")).strip(),
            done=bool(data.get("done", False)),
            created_at=str(data.get("created_at", "")),
            done_at=str(data.get("done_at", "")),
        )

    @staticmethod
    def new(text: str, done: bool = False) -> "TodoItem":
        stamp = _now()
        return TodoItem(
            id=secrets.token_hex(3),
            text=text.strip(),
            done=done,
            created_at=stamp,
            done_at=stamp if done else "",
        )


@dataclass
class TodoBoard:
    project: str
    cwd: str = ""
    repo_url: str = ""
    items: list[TodoItem] = field(default_factory=list)

    def open_items(self) -> list[TodoItem]:
        return [item for item in self.items if not item.done]

    def done_items(self) -> list[TodoItem]:
        return [item for item in self.items if item.done]

    def display_items(self) -> list[TodoItem]:
        return self.open_items() + self.done_items()

    def add(self, text: str, done: bool = False) -> TodoItem | None:
        cleaned = text.strip()
        if not cleaned:
            return None
        existing = self.find(cleaned)
        if existing is not None:
            if done and not existing.done:
                self._mark(existing, True)
            return existing
        item = TodoItem.new(cleaned, done=done)
        self.items.append(item)
        return item

    def find(self, token: str) -> TodoItem | None:
        needle = token.strip()
        if not needle:
            return None
        numbered = self.display_items()
        if needle.isdigit():
            index = int(needle)
            if 1 <= index <= len(numbered):
                return numbered[index - 1]
            return None
        exact = [item for item in self.items if item.text == needle]
        if len(exact) == 1:
            return exact[0]
        lowered = needle.lower()
        prefix = [item for item in self.items if item.text.lower().startswith(lowered)]
        if len(prefix) == 1:
            return prefix[0]
        contains = [item for item in self.items if lowered in item.text.lower()]
        if len(contains) == 1:
            return contains[0]
        return None

    def complete(self, token: str) -> TodoItem | None:
        item = self.find(token)
        if item is None:
            return None
        self._mark(item, True)
        return item

    def reopen(self, token: str) -> TodoItem | None:
        item = self.find(token)
        if item is None:
            return None
        self._mark(item, False)
        return item

    def replace(self, pairs: list[tuple[str, bool]]) -> None:
        by_text = {item.text: item for item in self.items if item.text}
        rebuilt: list[TodoItem] = []
        seen: set[str] = set()
        for text, done in pairs:
            cleaned = text.strip()
            if not cleaned or cleaned in seen:
                continue
            seen.add(cleaned)
            item = by_text.get(cleaned)
            if item is None:
                item = TodoItem.new(cleaned, done=done)
            else:
                self._mark(item, done)
            rebuilt.append(item)
        self.items = rebuilt

    def _mark(self, item: TodoItem, done: bool) -> None:
        if item.done == done:
            return
        item.done = done
        item.done_at = _now() if done else ""

    def to_json(self) -> dict:
        return {
            "project": self.project,
            "cwd": self.cwd,
            "repo_url": self.repo_url,
            "items": [item.to_json() for item in self.items],
        }

    @staticmethod
    def from_json(data: dict) -> "TodoBoard":
        items = []
        for raw in data.get("items", []) or []:
            if not isinstance(raw, dict):
                continue
            item = TodoItem.from_json(raw)
            if item.text:
                items.append(item)
        return TodoBoard(
            project=str(data.get("project", "")),
            cwd=str(data.get("cwd", "")),
            repo_url=str(data.get("repo_url", "")),
            items=items,
        )


def load_board(cwd: str, repo_url: str = "") -> TodoBoard:
    key = project_id(cwd, repo_url)
    path = todo_root() / f"{_slug(key)}.json"
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            board = TodoBoard.from_json(data)
            board.project = key
            board.cwd = str(Path(cwd).expanduser().resolve())
            board.repo_url = _normalize_repo(repo_url) or board.repo_url
            return board
        except (OSError, json.JSONDecodeError, TypeError, KeyError):
            pass
    return TodoBoard(
        project=key,
        cwd=str(Path(cwd).expanduser().resolve()),
        repo_url=_normalize_repo(repo_url),
    )


def save_board(board: TodoBoard) -> None:
    root = todo_root()
    path = root / f"{_slug(board.project)}.json"
    if not board.items and not path.exists():
        return
    root.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(board.to_json(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def parse_snapshot_line(line: str) -> tuple[str, bool] | None:
    stripped = line.strip()
    if not stripped:
        return None
    match = SNAPSHOT_LINE_RE.match(stripped)
    if match:
        box, mark, text = match.groups()
        cleaned = (text or "").strip()
        if not cleaned:
            return None
        if mark in ("✔", "✓"):
            return cleaned, True
        if mark == "•":
            return cleaned, False
        return cleaned, (box or " ").lower() == "x"
    if stripped.startswith("#"):
        return None
    return stripped, False


def parse_todo_fence(body: str) -> list[tuple[str, bool]]:
    pairs: list[tuple[str, bool]] = []
    for raw in body.splitlines():
        parsed = parse_snapshot_line(raw)
        if parsed is None:
            continue
        pairs.append(parsed)
    return pairs


def apply_protocol(board: TodoBoard, text: str) -> tuple[str, bool]:
    changed = False
    visible = text
    fences = list(FENCE_RE.finditer(text))
    if fences:
        pairs = parse_todo_fence(fences[-1].group(1))
        board.replace(pairs)
        changed = True
        visible = FENCE_RE.sub("", visible)
    tags = list(TAG_RE.finditer(visible))
    if tags:
        for match in tags:
            action = match.group(1)
            token = match.group(2).strip()
            if action == "+":
                board.add(token)
            elif action in ("x", "X"):
                board.complete(token)
            elif action == "~":
                board.reopen(token)
            elif action == "-":
                found = board.find(token)
                if found is not None:
                    board.items = [item for item in board.items if item.id != found.id]
            changed = True
        visible = TAG_RE.sub("", visible)
    visible = re.sub(r"\n{3,}", "\n\n", visible).strip("\n")
    if visible.startswith("\n"):
        visible = visible[1:]
    return visible, changed


def as_fence(board: TodoBoard) -> str:
    if not board.items:
        return "```todo\n```"
    lines = ["```todo"]
    for item in board.items:
        mark = "[x]" if item.done else "[ ]"
        lines.append(f"{mark} {item.text}")
    lines.append("```")
    return "\n".join(lines)


def header_line(board: TodoBoard, label: str) -> str:
    open_n = len(board.open_items())
    done_n = len(board.done_items())
    return f"To-do · {label} · 해야 할 것 {open_n} · 완료 {done_n}"


def board_rows(board: TodoBoard) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = [("open_header", "해야 할 것")]
    index = 1
    opens = board.open_items()
    dones = board.done_items()
    if not opens:
        rows.append(("empty", "(아직 없음)"))
    else:
        for item in opens:
            rows.append(("open", f"{index}. [ ] {item.text}"))
            index += 1
    rows.append(("done_header", "완료"))
    if not dones:
        rows.append(("empty", "(없음)"))
    else:
        for item in dones:
            rows.append(("done", f"{index}. [x] {item.text}"))
            index += 1
    return rows


def render_board(board: TodoBoard, label: str = "", width: int = 80) -> str:
    title = header_line(board, label or Path(board.cwd).name or board.project)
    lines = [title, "-" * min(width, max(8, len(title)))]
    for _, text in board_rows(board):
        lines.append(text)
    return "\n".join(lines)


def handle_todo_command(board: TodoBoard, line: str) -> str | None:
    stripped = line.strip()
    if stripped == "/todo":
        rest = ""
    elif stripped.startswith("/todo ") or stripped.startswith("/todo\t"):
        rest = stripped[len("/todo") :].strip()
    else:
        return None
    if not rest or rest == "help":
        return (
            "대시보드가 위에 있습니다. "
            "/todo add 항목  ·  /todo done 번호또는내용  ·  /todo undone 번호또는내용"
        )
    parts = rest.split(None, 1)
    cmd = parts[0]
    arg = parts[1].strip() if len(parts) > 1 else ""
    if cmd == "add":
        if not arg:
            return "추가할 항목을 쓰세요: /todo add $5 * 2 = $10"
        item = board.add(arg)
        return f"추가: {item.text}" if item else "추가하지 못했습니다."
    if cmd in ("done", "check", "x"):
        if not arg:
            return "완료할 항목 번호나 내용을 쓰세요: /todo done 1"
        item = board.complete(arg)
        return f"완료: {item.text}" if item else f"항목을 찾지 못했습니다: {arg}"
    if cmd in ("undone", "open"):
        if not arg:
            return "되돌릴 항목 번호나 내용을 쓰세요: /todo undone 1"
        item = board.reopen(arg)
        return f"다시 열림: {item.text}" if item else f"항목을 찾지 못했습니다: {arg}"
    return f"모르는 /todo 명령입니다: {cmd}"
