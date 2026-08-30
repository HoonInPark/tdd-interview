from __future__ import annotations

import subprocess

from cursor_sdk import (
    AgentDefinition,
    AgentOptions,
    CloudAgentOptions,
    CloudRepository,
    ModelParameterValue,
    ModelSelection,
)

from tdd_interview import prompts

SUPERVISOR_MODEL_ID = "grok-4.6"
SUPERVISOR_FALLBACK_IDS = ("grok-4.6", "grok-4.5", "composer-2.5")
WORKER_MODEL_ID = "grok-4.6"
WORKER_FALLBACK_ID = "composer-2.5"
GIT_TIMEOUT_SEC = 5
REPO_HINT = (
    "이 저장소가 Cursor에 연결되어 있는지 확인하세요 (Dashboard / GitHub App)."
)


def _composer(fast: bool) -> ModelSelection:
    return ModelSelection(
        id="composer-2.5",
        params=[ModelParameterValue(id="fast", value="true" if fast else "false")],
    )


def _grok_high_fast_preferred() -> ModelSelection:
    return ModelSelection(
        id=WORKER_MODEL_ID,
        params=[
            ModelParameterValue(id="effort", value="high"),
            ModelParameterValue(id="fast", value="true"),
        ],
    )


def _folded(text: object) -> str:
    return str(text or "").lower().replace("_", "-").replace(" ", "-")


def _marks_extra_high(text: object) -> bool:
    folded = _folded(text)
    return "extra-high" in folded or "xhigh" in folded or "extrahigh" in folded


def _marks_fast(text: object) -> bool:
    return "fast" in _folded(text)


def _marks_high(text: object) -> bool:
    if _marks_extra_high(text):
        return False
    return "high" in _folded(text)


def _variant_is_extra_high_fast(variant: object) -> bool:
    extra_high = _marks_extra_high(getattr(variant, "display_name", "")) or _marks_extra_high(
        getattr(variant, "description", "")
    )
    fast = _marks_fast(getattr(variant, "display_name", "")) or _marks_fast(
        getattr(variant, "description", "")
    )
    saw_fast_param = False
    fast_from_param = False
    for param in getattr(variant, "params", ()) or ():
        param_id = getattr(param, "id", "")
        param_val = getattr(param, "value", "")
        if _marks_extra_high(param_id) or _marks_extra_high(param_val):
            extra_high = True
        if _folded(param_id) != "fast":
            continue
        saw_fast_param = True
        fast_from_param = _folded(param_val) in ("true", "1", "yes")
    if saw_fast_param:
        fast = fast_from_param
    return extra_high and fast


def _variant_is_high_fast(variant: object) -> bool:
    high = _marks_high(getattr(variant, "display_name", "")) or _marks_high(
        getattr(variant, "description", "")
    )
    fast = _marks_fast(getattr(variant, "display_name", "")) or _marks_fast(
        getattr(variant, "description", "")
    )
    saw_fast_param = False
    fast_from_param = False
    for param in getattr(variant, "params", ()) or ():
        param_id = getattr(param, "id", "")
        param_val = getattr(param, "value", "")
        if _marks_high(param_id) or _marks_high(param_val):
            high = True
        if _folded(param_id) != "fast":
            continue
        saw_fast_param = True
        fast_from_param = _folded(param_val) in ("true", "1", "yes")
    if saw_fast_param:
        fast = fast_from_param
    return high and fast


def _high_fast_params(model: object) -> list[ModelParameterValue]:
    selected: list[ModelParameterValue] = []
    has_high = False
    has_fast = False
    for definition in getattr(model, "parameters", ()) or ():
        param_id = str(getattr(definition, "id", "") or "")
        if not param_id:
            continue
        param_key = _folded(param_id)
        values = getattr(definition, "values", ()) or ()
        if param_key == "fast":
            selected.append(ModelParameterValue(id=param_id, value="true"))
            has_fast = True
            continue
        if param_key not in ("effort", "thinking") and "effort" not in param_key and "thinking" not in param_key:
            continue
        picked = ""
        for item in values:
            raw = str(getattr(item, "value", "") or "")
            label = str(getattr(item, "display_name", "") or "")
            if _marks_high(raw) or _marks_high(label):
                picked = raw
                break
        if picked:
            selected.append(ModelParameterValue(id=param_id, value=picked))
            has_high = True
    if not has_high or not has_fast:
        return []
    return selected


def _grok_high_fast_selection(model: object) -> ModelSelection:
    model_id = str(getattr(model, "id", "") or WORKER_MODEL_ID)
    for variant in getattr(model, "variants", ()) or ():
        if not _variant_is_high_fast(variant):
            continue
        mapped: list[ModelParameterValue] = []
        for param in getattr(variant, "params", ()) or ():
            param_id = str(getattr(param, "id", "") or "")
            if not param_id:
                continue
            param_val = getattr(param, "value", "")
            mapped.append(
                ModelParameterValue(
                    id=param_id,
                    value="" if param_val is None else str(param_val),
                )
            )
        return ModelSelection(id=model_id, params=mapped)
    params = _high_fast_params(model)
    if params:
        return ModelSelection(id=model_id, params=params)
    return _grok_high_fast_preferred()


def _extra_high_fast_params(model: object) -> list[ModelParameterValue]:
    selected: list[ModelParameterValue] = []
    has_extra_high = False
    has_fast = False
    for definition in getattr(model, "parameters", ()) or ():
        param_id = str(getattr(definition, "id", "") or "")
        if not param_id:
            continue
        param_key = _folded(param_id)
        values = getattr(definition, "values", ()) or ()
        if param_key == "fast":
            selected.append(ModelParameterValue(id=param_id, value="true"))
            has_fast = True
            continue
        if param_key not in ("effort", "thinking") and "effort" not in param_key and "thinking" not in param_key:
            continue
        picked = ""
        for item in values:
            raw = str(getattr(item, "value", "") or "")
            label = str(getattr(item, "display_name", "") or "")
            if _marks_extra_high(raw) or _marks_extra_high(label):
                picked = raw
                break
        if picked:
            selected.append(ModelParameterValue(id=param_id, value=picked))
            has_extra_high = True
    if not has_extra_high or not has_fast:
        return []
    return selected


def _grok_extra_high_fast_selection(model: object) -> str | ModelSelection:
    model_id = str(getattr(model, "id", "") or SUPERVISOR_MODEL_ID)
    for variant in getattr(model, "variants", ()) or ():
        if not _variant_is_extra_high_fast(variant):
            continue
        mapped: list[ModelParameterValue] = []
        for param in getattr(variant, "params", ()) or ():
            param_id = str(getattr(param, "id", "") or "")
            if not param_id:
                continue
            param_val = getattr(param, "value", "")
            mapped.append(
                ModelParameterValue(
                    id=param_id,
                    value="" if param_val is None else str(param_val),
                )
            )
        return ModelSelection(id=model_id, params=mapped)
    params = _extra_high_fast_params(model)
    if params:
        return ModelSelection(id=model_id, params=params)
    return ModelSelection(id=model_id)


def resolve_supervisor_model(api_key: str) -> str | ModelSelection:
    try:
        from cursor_sdk import Cursor

        models = Cursor.models.list(api_key=api_key)
    except Exception:
        return SUPERVISOR_MODEL_ID

    catalog: dict[str, object] = {}
    for model in list(models) if models is not None else []:
        model_id = getattr(model, "id", None)
        if not model_id:
            continue
        catalog[str(model_id)] = model

    grok = catalog.get(SUPERVISOR_MODEL_ID)
    if grok is not None:
        return _grok_extra_high_fast_selection(grok)

    for fallback_id in SUPERVISOR_FALLBACK_IDS[1:]:
        if fallback_id in catalog:
            return fallback_id
    return SUPERVISOR_MODEL_ID


def resolve_worker_model(api_key: str | None = None) -> ModelSelection:
    preferred = _grok_high_fast_preferred()
    if not api_key:
        return preferred
    try:
        from cursor_sdk import Cursor

        models = Cursor.models.list(api_key=api_key)
    except Exception:
        return preferred

    catalog: dict[str, object] = {}
    for model in list(models) if models is not None else []:
        model_id = getattr(model, "id", None)
        if not model_id:
            continue
        catalog[str(model_id)] = model

    grok = catalog.get(WORKER_MODEL_ID)
    if grok is not None:
        return _grok_high_fast_selection(grok)

    if WORKER_FALLBACK_ID in catalog:
        return _composer(fast=True)

    return preferred


def worker_definitions(api_key: str | None = None) -> dict[str, AgentDefinition]:
    model = resolve_worker_model(api_key)
    return {
        "tdd-brief": AgentDefinition(
            description=(
                "Create post-red (or one-time bootstrap) non-test stubs. "
                "No behavior. No tests or test runner."
            ),
            prompt=prompts.BRIEF,
            model=model,
        ),
        "tdd-test": AgentDefinition(
            description=(
                "Implement only the user's specified tests as test code. "
                "Leave them red. Python=pytest, C++=gtest."
            ),
            prompt=prompts.TEST,
            model=model,
        ),
        "tdd-green": AgentDefinition(
            description=(
                "Make the newly specified tests pass with the named strategy, "
                "then the whole suite. Do not edit tests. Python=pytest, C++=gtest."
            ),
            prompt=prompts.GREEN,
            model=model,
        ),
        "tdd-refactor": AgentDefinition(
            description=(
                "Remove only the named duplication. "
                "No new tests. No behavior change. Python=pytest, C++=gtest."
            ),
            prompt=prompts.REFACTOR,
            model=model,
        ),
    }


def _git(cwd: str, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SEC,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or "").strip()


def normalize_repo_url(raw: str) -> str:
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


def resolve_repo(cwd: str) -> tuple[str, str]:
    inside = _git(cwd, "rev-parse", "--is-inside-work-tree")
    if inside is None or inside.lower() != "true":
        return "", ""
    remotes_text = _git(cwd, "remote")
    if remotes_text is None:
        return "", ""
    remotes = [name for name in remotes_text.splitlines() if name]
    if not remotes:
        return "", ""
    remote_name = ""
    if "origin" in remotes:
        remote_name = "origin"
    elif len(remotes) == 1:
        remote_name = remotes[0]
    else:
        return "", ""
    raw_url = _git(cwd, "remote", "get-url", remote_name)
    repo_url = normalize_repo_url(raw_url or "")
    if not repo_url:
        return "", ""
    branch = _git(cwd, "branch", "--show-current")
    starting_ref = branch if branch else ""
    return repo_url, starting_ref


def repo_create_hint(api_key: str, repo_url: str) -> str:
    if not repo_url:
        return ""
    try:
        from cursor_sdk import Cursor

        listed = Cursor.repositories.list(api_key=api_key)
    except Exception:
        return REPO_HINT
    wanted = normalize_repo_url(repo_url)
    connected: list[str] = []
    for item in list(listed) if listed is not None else []:
        connected.append(normalize_repo_url(str(getattr(item, "url", "") or "")))
    if wanted and wanted not in connected:
        return REPO_HINT + " origin(" + repo_url + ")이 연결된 저장소 목록에 없습니다."
    return REPO_HINT


def agent_options(
    api_key: str,
    repo_url: str = "",
    starting_ref: str = "",
    session_id: str = "",
    cwd: str = "",
) -> AgentOptions:
    repos: list[CloudRepository] = []
    if repo_url:
        repos.append(
            CloudRepository(
                url=repo_url,
                starting_ref=starting_ref or None,
            )
        )
    metadata = {
        "session_id": session_id,
        "cwd": cwd,
    }
    return AgentOptions(
        api_key=api_key,
        name="tdd-interview",
        model=resolve_supervisor_model(api_key),
        cloud=CloudAgentOptions(
            repos=repos,
            work_on_current_branch=False,
            auto_create_pr=False,
            skip_reviewer_request=True,
            metadata=metadata,
        ),
        agents=worker_definitions(api_key),
    )
