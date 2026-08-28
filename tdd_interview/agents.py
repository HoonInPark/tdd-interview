from __future__ import annotations

from cursor_sdk import (
    AgentDefinition,
    AgentOptions,
    LocalAgentOptions,
    ModelParameterValue,
    ModelSelection,
)

from tdd_interview import prompts

SUPERVISOR_MODEL_ID = "cursor-grok-4.6-xhigh-fast"
SUPERVISOR_TOOLS = ("read", "grep", "glob", "ls", "task")


def _composer(fast: bool) -> ModelSelection:
    return ModelSelection(
        id="composer-2.5",
        params=[ModelParameterValue(id="fast", value="true" if fast else "false")],
    )


def resolve_supervisor_model(api_key: str) -> str | ModelSelection:
    try:
        from cursor_sdk import Cursor

        models = Cursor.models.list(api_key=api_key)
    except Exception:
        return SUPERVISOR_MODEL_ID

    rows = list(models) if models is not None else []
    ids: list[str] = []
    extras: list[tuple[str, str]] = []
    for model in rows:
        model_id = getattr(model, "id", None)
        if not model_id:
            continue
        ids.append(model_id)
        label = " ".join(
            str(getattr(model, name, "") or "")
            for name in ("display_name", "name", "label")
        ).lower()
        extras.append((model_id, label))

    if SUPERVISOR_MODEL_ID in ids:
        return SUPERVISOR_MODEL_ID
    for model_id, label in extras:
        if "xhigh-fast" in model_id or (
            "grok" in (model_id + " " + label)
            and "extra high" in label
            and "fast" in label
        ):
            return model_id
    return SUPERVISOR_MODEL_ID


def worker_definitions() -> dict[str, AgentDefinition]:
    return {
        "tdd-brief": AgentDefinition(
            description=(
                "Implement non-test artifacts for this increment. "
                "No tests or test runner."
            ),
            prompt=prompts.BRIEF,
            model=_composer(fast=False),
        ),
        "tdd-test": AgentDefinition(
            description=(
                "Implement only the user's specified tests as test code. "
                "Leave them red. Python=pytest, C++=gtest."
            ),
            prompt=prompts.TEST,
            model=_composer(fast=True),
        ),
        "tdd-green": AgentDefinition(
            description=(
                "Make all other existing tests pass. Do not edit the newly "
                "specified tests. Python=pytest, C++=gtest."
            ),
            prompt=prompts.GREEN,
            model=_composer(fast=True),
        ),
    }


def agent_options(api_key: str, cwd: str) -> AgentOptions:
    return AgentOptions(
        api_key=api_key,
        name="tdd-interview",
        model=resolve_supervisor_model(api_key),
        local=LocalAgentOptions(cwd=cwd, setting_sources=[]),
        agents=worker_definitions(),
        tools=list(SUPERVISOR_TOOLS),
    )
