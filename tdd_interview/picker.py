from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from collections.abc import Callable

from tdd_interview.script import QUESTION_BY_ID, InterviewRecord, format_facts


@dataclass(frozen=True)
class Pick:
    pace: str
    next_id: str


def sequential_pick(remaining_ids: list[str]) -> Pick:
    if not remaining_ids:
        return Pick(pace="slow", next_id="")
    return Pick(pace="slow", next_id=remaining_ids[0])


def _extract_json_object(text: str) -> dict | None:
    stripped = (text or "").strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(stripped[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def parse_pick(text: str, remaining_ids: list[str]) -> Pick | None:
    data = _extract_json_object(text)
    if data is None:
        return None
    pace = str(data.get("pace", "")).strip().lower()
    next_id = str(data.get("next_id", "")).strip()
    if pace not in ("fast", "slow"):
        return None
    if next_id not in remaining_ids:
        return None
    return Pick(pace=pace, next_id=next_id)


def picker_prompt(record: InterviewRecord, remaining_ids: list[str]) -> str:
    remaining_lines: list[str] = []
    for qid in remaining_ids:
        item = QUESTION_BY_ID.get(qid)
        title = item.title if item is not None else qid
        remaining_lines.append(f"- {qid} — {title}")
    facts = format_facts(record)
    if not facts:
        facts = "(none yet)"
    remaining = "\n".join(remaining_lines) if remaining_lines else "(none)"
    return (
        "You pick the next predetermined TDD interview question. "
        "Do not invent an id. Do not write a new question.\n\n"
        "Answered facts:\n"
        f"{facts}\n\n"
        "Remaining questions (id — title):\n"
        f"{remaining}\n\n"
        "Decide if the user is moving fast or slow from those answers, "
        "then choose exactly one remaining id.\n"
        "Fast: skip toward the next critical TDD gate "
        "(still must pick from remaining).\n"
        "Slow: pick a more foundational remaining id.\n\n"
        "Reply with a single JSON object only:\n"
        '{"pace":"fast"|"slow","next_id":"<one remaining id>"}'
    )


def _sdk_prompt(message: str, api_key: str) -> str:
    from cursor_sdk import Agent, AgentOptions, LocalAgentOptions

    from tdd_interview.agents import resolve_worker_model

    with tempfile.TemporaryDirectory(prefix="tdd-picker-") as work:
        options = AgentOptions(
            api_key=api_key,
            name="tdd-interview-picker",
            model=resolve_worker_model(api_key),
            local=LocalAgentOptions(cwd=work),
            tools=[],
        )
        result = Agent.prompt(message, options)
    return str(getattr(result, "result", "") or "")


def pick_next_question(
    record: InterviewRecord,
    remaining_ids: list[str],
    api_key: str,
    *,
    prompt_fn: Callable[[str], str] | None = None,
) -> Pick:
    if not remaining_ids:
        return sequential_pick(remaining_ids)
    message = picker_prompt(record, remaining_ids)
    try:
        if prompt_fn is not None:
            text = prompt_fn(message)
        else:
            text = _sdk_prompt(message, api_key)
        parsed = parse_pick(text, remaining_ids)
        if parsed is not None:
            return parsed
    except Exception:
        pass
    return sequential_pick(remaining_ids)
