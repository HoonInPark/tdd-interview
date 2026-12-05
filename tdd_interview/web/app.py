"""Relay HTTP API.

EventSource cannot set Authorization headers. Use POST /api/login so the
HttpOnly cookie tdd_relay authenticates GET /api/sessions/{id}/events.
Query ?token= is rejected. Bearer Authorization works for non-EventSource
clients. Cookie-authenticated POST/PUT/PATCH/DELETE also need
X-Requested-With: tdd-interview.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tdd_interview import auth
from tdd_interview import session
from tdd_interview.engine import (
    AgentPool,
    TurnResult,
    default_create_agent,
    default_resume_agent,
    handle_line,
    load_record,
    load_transcript,
    normalize_record,
    start_session,
    uses_cloud_runtime,
)
from tdd_interview.script import pending_gates

COOKIE_NAME = "tdd_relay"
CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "tdd-interview"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
QUEUE_CAPACITY = 1024


class AuthDenied(Exception):
    def __init__(self, status: int) -> None:
        self.status = status


class LoginIn(BaseModel):
    token: str


class CreateSessionIn(BaseModel):
    cwd: str | None = None


class MessageIn(BaseModel):
    text: str = Field(default="")


def default_token_path() -> Path:
    home = os.environ.get("HOME") or str(Path.home())
    return Path(home) / ".tdd-interview" / "web-token"


def _is_hex_token(raw: str) -> bool:
    if len(raw) != 64:
        return False
    try:
        int(raw, 16)
    except ValueError:
        return False
    return True


def load_web_token(path: Path | None = None) -> str:
    target = path or default_token_path()
    try:
        raw = target.read_text(encoding="utf-8").strip()
    except OSError as err:
        raise RuntimeError("web-token 파일을 읽을 수 없습니다.") from err
    if not _is_hex_token(raw):
        raise RuntimeError("web-token 파일이 올바르지 않습니다.")
    return raw


def ensure_web_token(path: Path | None = None) -> str:
    target = path or default_token_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file():
        token = secrets.token_hex(32)
        fd = os.open(
            str(target),
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            os.write(fd, (token + "\n").encode("utf-8"))
        finally:
            os.close(fd)
        return token
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass
    return load_web_token(target)


def _tokens_match(given: str, expected: str) -> bool:
    if not given or not expected:
        return False
    if len(given) != len(expected):
        return False
    return secrets.compare_digest(given, expected)


def _origin_matches_host(origin: str, host: str) -> bool:
    if not origin or not host:
        return False
    parsed = urlparse(origin)
    if parsed.scheme not in ("http", "https"):
        return False
    return parsed.netloc.lower() == host.lower()


def _request_is_https(request: Request) -> bool:
    return request.url.scheme == "https"


# TODO : concurrency design for agent pool / SSE hub / session locks
class EventHub:
    def __init__(self) -> None:
        self._subs: dict[str, list[asyncio.Queue]] = {}

    def subscribe(self, session_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_CAPACITY)
        found = self._subs.get(session_id)
        if found is None:
            self._subs[session_id] = [queue]
        else:
            found.append(queue)
        return queue

    def unsubscribe(self, session_id: str, queue: asyncio.Queue) -> None:
        found = self._subs.get(session_id)
        if not found:
            return
        if queue in found:
            found.remove(queue)
        if not found:
            self._subs.pop(session_id, None)

    def publish(self, session_id: str, event: str, data: dict) -> None:
        item = (event, data)
        for queue in list(self._subs.get(session_id, [])):
            try:
                queue.put_nowait(item)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    queue.put_nowait(item)
                except asyncio.QueueFull:
                    pass


def session_public(state: session.Session) -> dict:
    return {
        "id": state.id,
        "cwd": state.cwd,
        "summary": state.summary,
        "updated_at": state.updated_at,
        "completed": state.completed,
        "agent_id": state.agent_id,
    }


def _static_dir() -> Path:
    return Path(__file__).resolve().parent / "static"


def create_app(
    *,
    token: str | None = None,
    create_agent=None,
    resume_agent=None,
    api_key_fn=None,
    picker_fn=None,
) -> FastAPI:
    expected = token if token is not None else load_web_token()
    if not _is_hex_token(expected):
        raise RuntimeError("web-token 이 올바르지 않습니다.")
    pool = AgentPool(
        create_agent or default_create_agent,
        resume_agent or default_resume_agent,
    )
    hub = EventHub()
    locks: dict[str, asyncio.Lock] = {}
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.token = expected
    app.state.pool = pool
    app.state.hub = hub
    app.state.locks = locks
    app.state.api_key_fn = api_key_fn or auth.resolve_api_key
    app.state.picker_fn = picker_fn

    @app.exception_handler(AuthDenied)
    async def _denied(_request: Request, exc: AuthDenied) -> JSONResponse:
        return JSONResponse({"ok": False}, status_code=exc.status)

    def require_auth(request: Request) -> str:
        if "token" in request.query_params:
            raise AuthDenied(401)
        header = request.headers.get("authorization")
        if header is not None:
            prefix = "Bearer "
            if not header.startswith(prefix):
                raise AuthDenied(401)
            given = header[len(prefix) :].strip()
            if not _tokens_match(given, expected):
                raise AuthDenied(401)
            return "bearer"
        cookie = request.cookies.get(COOKIE_NAME)
        if cookie is None:
            raise AuthDenied(401)
        if not _tokens_match(cookie, expected):
            raise AuthDenied(401)
        origin = request.headers.get("origin")
        if origin is not None:
            host = request.headers.get("host") or ""
            if not _origin_matches_host(origin, host):
                raise AuthDenied(401)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            csrf = request.headers.get(CSRF_HEADER)
            if csrf != CSRF_VALUE:
                raise AuthDenied(403)
        return "cookie"

    # TODO : concurrency design for agent pool / SSE hub / session locks
    def session_lock(session_id: str) -> asyncio.Lock:
        found = locks.get(session_id)
        if found is None:
            found = asyncio.Lock()
            locks[session_id] = found
        return found

    async def run_locked_thread(fn):
        worker = asyncio.create_task(asyncio.to_thread(fn))
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            try:
                await worker
            except Exception:
                pass
            raise

    def load_state(session_id: str) -> session.Session:
        try:
            return session.load(session_id)
        except FileNotFoundError:
            raise AuthDenied(404) from None
        except ValueError:
            raise AuthDenied(404) from None

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/api/login")
    async def login(body: LoginIn, request: Request) -> JSONResponse:
        if "token" in request.query_params:
            return JSONResponse({"ok": False}, status_code=401)
        if not _tokens_match(body.token, expected):
            return JSONResponse({"ok": False}, status_code=401)
        response = JSONResponse({"ok": True})
        response.set_cookie(
            COOKIE_NAME,
            expected,
            httponly=True,
            samesite="lax",
            path="/",
            secure=_request_is_https(request),
        )
        return response

    @app.post("/api/logout")
    async def logout(request: Request) -> JSONResponse:
        require_auth(request)
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE_NAME, path="/")
        return response

    @app.get("/api/me")
    async def me(request: Request) -> dict:
        require_auth(request)
        return {"ok": True}

    @app.get("/api/sessions")
    async def list_sessions(request: Request) -> dict:
        require_auth(request)
        items = []
        for item in session.list_sessions():
            items.append(session_public(item))
        return {"sessions": items}

    @app.post("/api/sessions")
    async def create_session(body: CreateSessionIn, request: Request) -> JSONResponse:
        require_auth(request)
        raw_cwd = body.cwd if body.cwd is not None else os.getcwd()
        if not raw_cwd:
            return JSONResponse({"ok": False}, status_code=400)
        cwd = str(Path(raw_cwd).expanduser().resolve())
        if not Path(cwd).is_dir():
            return JSONResponse({"ok": False}, status_code=400)
        api_key = app.state.api_key_fn()
        if not api_key:
            return JSONResponse({"ok": False}, status_code=503)

        def create_state():
            from tdd_interview.agents import resolve_repo

            repo_url, starting_ref = resolve_repo(cwd)
            return session.create(
                cwd,
                repo_url=repo_url,
                starting_ref=starting_ref,
                runtime="cloud",
            )

        try:
            state = await asyncio.to_thread(create_state)
        except Exception:
            return JSONResponse({"ok": False}, status_code=502)
        lock = session_lock(state.id)
        async with lock:
            def boot():
                from tdd_interview.engine import persist_agent

                agent = pool.get(state, api_key)
                persist_agent(state, agent)
                return start_session(state, agent)

            try:
                result = await run_locked_thread(boot)
            except Exception:
                return JSONResponse({"ok": False}, status_code=502)
        payload = session_public(state)
        payload["messages"] = result.messages
        if result.code != 0:
            hub.publish(
                state.id,
                "error",
                {
                    "error": "gate_failed",
                    "text": "Gate failed.",
                    "messages": result.messages,
                },
            )
            payload["ok"] = False
            payload["error"] = "gate_failed"
            return JSONResponse(payload, status_code=502)
        return JSONResponse(payload)

    @app.get("/api/sessions/{session_id}")
    async def get_session(session_id: str, request: Request):
        require_auth(request)
        state = load_state(session_id)
        payload = session_public(state)
        record = load_record(state)
        normalize_record(record)
        needs_drain = bool(pending_gates(record)) and uses_cloud_runtime(state)
        if needs_drain:
            api_key = app.state.api_key_fn()
            if api_key:
                lock = session_lock(session_id)
                async with lock:
                    def open_existing():
                        fresh = session.load(state.id)
                        rec = load_record(fresh)
                        normalize_record(rec)
                        if not pending_gates(rec):
                            return TurnResult(
                                messages=load_transcript(fresh.id),
                                done=False,
                                code=0,
                            )
                        agent = pool.get(fresh, api_key)
                        return start_session(fresh, agent)

                    try:
                        result = await run_locked_thread(open_existing)
                    except Exception:
                        messages = load_transcript(state.id)
                        hub.publish(
                            session_id,
                            "error",
                            {
                                "error": "gate_failed",
                                "text": "Gate failed.",
                                "messages": messages,
                            },
                        )
                        payload = session_public(session.load(state.id))
                        payload["ok"] = False
                        payload["error"] = "gate_failed"
                        payload["messages"] = messages
                        return JSONResponse(payload, status_code=502)
                if result.code != 0:
                    hub.publish(
                        session_id,
                        "error",
                        {
                            "error": "gate_failed",
                            "text": "Gate failed.",
                            "messages": result.messages,
                        },
                    )
                    payload = session_public(session.load(state.id))
                    payload["ok"] = False
                    payload["error"] = "gate_failed"
                    payload["messages"] = result.messages
                    return JSONResponse(payload, status_code=502)
                payload = session_public(session.load(state.id))
                payload["messages"] = result.messages
                return payload
        payload["messages"] = load_transcript(state.id)
        return payload

    @app.post("/api/sessions/{session_id}/messages")
    async def post_message(
        session_id: str,
        body: MessageIn,
        request: Request,
    ) -> JSONResponse:
        require_auth(request)
        state = load_state(session_id)
        if not uses_cloud_runtime(state):
            return JSONResponse({"ok": False}, status_code=400)
        api_key = app.state.api_key_fn()
        if not api_key:
            return JSONResponse({"ok": False}, status_code=503)
        lock = session_lock(session_id)
        async with lock:
            loop = asyncio.get_running_loop()

            def on_delta(text: str) -> None:
                loop.call_soon_threadsafe(
                    hub.publish,
                    session_id,
                    "delta",
                    {"text": text},
                )

            def work():
                fresh = session.load(state.id)
                agent = pool.get(fresh, api_key)
                return handle_line(
                    fresh,
                    agent,
                    body.text,
                    api_key=api_key,
                    picker_fn=app.state.picker_fn,
                    on_delta=on_delta,
                )

            try:
                result = await run_locked_thread(work)
            except Exception:
                return JSONResponse({"ok": False}, status_code=502)
        payload = {"messages": result.messages, "busy": False}
        if result.done:
            payload["done"] = True
        if result.code != 0:
            hub.publish(
                session_id,
                "error",
                {
                    "error": "gate_failed",
                    "text": "Gate failed.",
                    "messages": result.messages,
                },
            )
            payload["ok"] = False
            payload["error"] = "gate_failed"
            return JSONResponse(payload, status_code=502)
        return JSONResponse(payload)

    @app.get("/api/sessions/{session_id}/events")
    async def session_events(session_id: str, request: Request) -> StreamingResponse:
        require_auth(request)
        load_state(session_id)

        async def stream():
            queue = hub.subscribe(session_id)
            try:
                yield ": connected\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        event, data = await asyncio.wait_for(queue.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    payload = json.dumps(data, ensure_ascii=False)
                    yield f"event: {event}\ndata: {payload}\n\n"
            finally:
                hub.unsubscribe(session_id, queue)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    static_dir = _static_dir()
    if static_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
    else:

        @app.get("/")
        def missing_ui() -> HTMLResponse:
            return HTMLResponse(
                "<!DOCTYPE html><title>Not Found</title>",
                status_code=404,
            )

    return app


def _tailscale_ipv4() -> str:
    try:
        result = subprocess.run(
            ["tailscale", "ip", "-4"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if result.returncode != 0:
        return ""
    line = (result.stdout or "").strip().splitlines()
    if not line:
        return ""
    return line[0].strip()


def run_serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> int:
    if not host:
        print("host가 비어 있습니다.", file=sys.stderr)
        return 1
    if port < 1 or port > 65535:
        print("--port 범위는 1-65535 입니다.", file=sys.stderr)
        return 1
    try:
        token = ensure_web_token()
    except RuntimeError as err:
        print(str(err), file=sys.stderr)
        return 1
    app = create_app(token=token)
    print(f"http://{host}:{port}", flush=True)
    print(token, flush=True)
    hint = _tailscale_ipv4()
    if hint:
        print(f"tailscale http://{hint}:{port}", flush=True)
    import uvicorn

    uvicorn.run(app, host=host, port=port)
    return 0
