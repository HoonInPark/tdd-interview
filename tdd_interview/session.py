from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def session_root() -> Path:
    home = os.environ.get("HOME") or str(Path.home())
    return Path(home) / ".tdd-interview" / "sessions"


@dataclass
class Session:
    id: str
    agent_id: str
    cwd: str
    updated_at: str
    completed: bool
    summary: str
    created_at: str = ""
    repo_url: str = ""
    runtime: str = ""
    starting_ref: str = ""
    interview: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {
            "id": self.id,
            "agent_id": self.agent_id,
            "cwd": self.cwd,
            "updated_at": self.updated_at,
            "created_at": self.created_at or self.updated_at,
            "completed": self.completed,
            "summary": self.summary,
            "repo_url": self.repo_url,
            "runtime": self.runtime,
            "starting_ref": self.starting_ref,
            "interview": dict(self.interview or {}),
        }

    @staticmethod
    def from_json(data: dict) -> "Session":
        updated = str(data.get("updated_at", ""))
        raw_interview = data.get("interview")
        interview = dict(raw_interview) if isinstance(raw_interview, dict) else {}
        return Session(
            id=str(data["id"]),
            agent_id=str(data["agent_id"]),
            cwd=str(data["cwd"]),
            updated_at=updated,
            created_at=str(data.get("created_at") or updated),
            completed=bool(data.get("completed", False)),
            summary=str(data.get("summary", "")),
            repo_url=str(data.get("repo_url", "")),
            runtime=str(data.get("runtime", "")),
            starting_ref=str(data.get("starting_ref", "")),
            interview=interview,
        )


def _safe_id(session_id: str) -> bool:
    if not session_id or session_id in (".", ".."):
        return False
    return "/" not in session_id and "\\" not in session_id and "\0" not in session_id


def _now() -> tuple[str, str]:
    utc = datetime.now(timezone.utc)
    compact = utc.strftime("%Y%m%dT%H%M%SZ")
    iso = utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    return compact, iso


def create(
    cwd: str,
    repo_url: str = "",
    starting_ref: str = "",
    runtime: str = "cloud",
) -> Session:
    root = session_root()
    root.mkdir(parents=True, exist_ok=True)
    compact, iso = _now()
    session_id = f"{compact}-{secrets.token_hex(3)}"
    while (root / f"{session_id}.json").exists():
        session_id = f"{compact}-{secrets.token_hex(3)}"
    session = Session(
        id=session_id,
        agent_id="",
        cwd=str(Path(cwd).resolve()),
        updated_at=iso,
        created_at=iso,
        completed=False,
        summary="(미작성)",
        repo_url=repo_url,
        runtime=runtime,
        starting_ref=starting_ref,
    )
    save(session)
    return session


def save(session: Session) -> None:
    if not _safe_id(session.id):
        raise ValueError(f"세션 id가 올바르지 않습니다: {session.id}")
    _, iso = _now()
    session.updated_at = iso
    root = session_root()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{session.id}.json"
    path.write_text(
        json.dumps(session.to_json(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def same_cwd(left: str, right: str) -> bool:
    try:
        return Path(left).resolve() == Path(right).resolve()
    except OSError:
        return os.path.normpath(left) == os.path.normpath(right)


def list_sessions(cwd: str | None = None) -> list[Session]:
    root = session_root()
    if not root.is_dir():
        return []
    items: list[Session] = []
    for path in root.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append(Session.from_json(data))
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            continue
    if cwd is not None:
        items = [item for item in items if same_cwd(item.cwd, cwd)]
    items.sort(key=lambda s: s.updated_at, reverse=True)
    return items


def load(session_id: str, cwd: str | None = None) -> Session:
    if not _safe_id(session_id):
        raise ValueError(f"세션 id가 올바르지 않습니다: {session_id}")
    exact = session_root() / f"{session_id}.json"
    if exact.is_file():
        found = Session.from_json(json.loads(exact.read_text(encoding="utf-8")))
        if cwd is None or same_cwd(found.cwd, cwd):
            return found
        scoped = [s for s in list_sessions(cwd=cwd) if s.id == found.id]
        if scoped:
            return scoped[0]
    local = [s for s in list_sessions(cwd=cwd) if s.id.startswith(session_id)]
    if len(local) == 1:
        return local[0]
    if len(local) > 1:
        raise ValueError(f"세션 id가 모호합니다: {session_id}")
    others = [s for s in list_sessions() if s.id.startswith(session_id)]
    if len(others) == 1:
        return others[0]
    if not others:
        raise FileNotFoundError(f"세션을 찾지 못했습니다: {session_id}")
    raise ValueError(f"세션 id가 모호합니다: {session_id}")
