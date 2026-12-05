from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_BACKEND_URL = "https://api2.cursor.sh"
SDK_AUTH_RELATIVE = (".cursor", "sdk", "auth.json")


def sdk_auth_path() -> Path:
    return Path.home().joinpath(*SDK_AUTH_RELATIVE)


def backend_url() -> str:
    raw = os.environ.get("CURSOR_BACKEND_URL", DEFAULT_BACKEND_URL).strip()
    return raw.rstrip("/") or DEFAULT_BACKEND_URL


def _bridge_dir() -> Path | None:
    try:
        import cursor_sdk
    except ImportError:
        return None
    bridge = Path(cursor_sdk.__file__).resolve().parent / "_vendor" / "bridge"
    node = bridge / "bin" / "node"
    sdk = bridge / "node_modules" / "@cursor" / "sdk"
    if node.is_file() and (sdk / "dist" / "esm" / "index.js").is_file():
        return bridge
    return None


def _stored_credentials() -> dict[str, Any] | None:
    path = sdk_auth_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    if raw.get("version") != 1:
        return None
    if not isinstance(raw.get("backendUrl"), str):
        return None
    if not isinstance(raw.get("apiKey"), str) or not raw["apiKey"].strip():
        return None
    if not isinstance(raw.get("createdAtMs"), (int, float)):
        return None
    expires = raw.get("apiKeyExpiresAtMs")
    if expires is not None and not isinstance(expires, (int, float)):
        return None
    email = raw.get("email")
    if email is not None and not isinstance(email, str):
        return None
    return raw


def stored_api_key() -> str | None:
    creds = _stored_credentials()
    if creds is None:
        return None
    expires = creds.get("apiKeyExpiresAtMs")
    if expires is not None:
        import time

        if float(expires) <= time.time() * 1000:
            return None
    if str(creds["backendUrl"]).rstrip("/") != backend_url():
        return None
    return str(creds["apiKey"]).strip()


def resolve_api_key() -> str | None:
    env_key = os.environ.get("CURSOR_API_KEY", "").strip()
    if env_key:
        return env_key
    return stored_api_key()


def login_status() -> dict[str, Any]:
    if os.environ.get("CURSOR_API_KEY", "").strip():
        return {"status": "logged-in", "source": "CURSOR_API_KEY"}
    creds = _stored_credentials()
    key = stored_api_key()
    if key is None:
        if creds is None:
            return {"status": "logged-out"}
        return {"status": "logged-out", "reason": "expired-or-backend-mismatch"}
    out: dict[str, Any] = {
        "status": "logged-in",
        "source": "sdk-login",
        "backendUrl": creds.get("backendUrl"),
    }
    if creds.get("email"):
        out["email"] = creds["email"]
    if creds.get("apiKeyExpiresAtMs") is not None:
        out["apiKeyExpiresAtMs"] = creds["apiKeyExpiresAtMs"]
    return out


def _run_official_sdk_auth(action: str) -> int:
    bridge = _bridge_dir()
    if bridge is None:
        print(
            "cursor-sdk 브라우저 로그인을 쓸 수 없습니다. "
            "tdd-interview install 후 다시 시도하거나 "
            "CURSOR_API_KEY 를 설정하세요.",
            file=sys.stderr,
        )
        return 1
    script = Path(__file__).with_name("sdk_login.mjs")
    if not script.is_file():
        print("로그인 스크립트가 없습니다.", file=sys.stderr)
        return 1
    node = bridge / "bin" / "node"
    sdk = bridge / "node_modules" / "@cursor" / "sdk"
    result = subprocess.run(
        [str(node), str(script), str(sdk), action],
        cwd=str(sdk),
        check=False,
        stdout=subprocess.PIPE,
        text=True,
    )
    return result.returncode


def login() -> int:
    print(
        "공식 Cursor SDK 브라우저 로그인을 시작합니다. "
        "CLI에 아이디/비밀번호를 넣지 않습니다.",
        file=sys.stderr,
    )
    code = _run_official_sdk_auth("login")
    if code != 0:
        print("로그인에 실패했습니다.", file=sys.stderr)
        return code if code else 1
    status = login_status()
    if status.get("status") != "logged-in":
        print("로그인은 끝났지만 저장된 키를 읽지 못했습니다.", file=sys.stderr)
        return 1
    email = status.get("email")
    if email:
        print(f"로그인했습니다: {email}", file=sys.stderr)
    else:
        print("로그인했습니다. 이제 tdd-interview 를 실행할 수 있습니다.", file=sys.stderr)
    return 0


def logout() -> int:
    code = _run_official_sdk_auth("logout")
    if code != 0:
        path = sdk_auth_path()
        try:
            path.unlink(missing_ok=True)
        except OSError as err:
            print(f"로그아웃에 실패했습니다: {err}", file=sys.stderr)
            return 1
    print("저장된 SDK 로그인을 지웠습니다.", file=sys.stderr)
    return 0


def print_status() -> int:
    status = login_status()
    if status.get("status") == "logged-in":
        source = status.get("source")
        if source == "CURSOR_API_KEY":
            print("로그인됨 (CURSOR_API_KEY)")
        else:
            email = status.get("email") or ""
            suffix = f"  {email}" if email else ""
            print("로그인됨 (브라우저 SDK 로그인)" + suffix)
        return 0
    print("로그인되어 있지 않습니다.")
    return 1
