from __future__ import annotations

import asyncio
import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from tdd_interview import session as session_mod
from tdd_interview.cli import HELP, parse_args
from tdd_interview.picker import sequential_pick
from tdd_interview.script import GATE_TEST, InterviewRecord
from tdd_interview.web.app import create_app, default_token_path, ensure_web_token

TOKEN = "a" * 64


class FakeAgent:
    agent_id = "bc-fake"

    def send(self, prompt: str) -> None:
        raise AssertionError("tests must not call the Cursor SDK")


def fake_create(_state, _api_key):
    return FakeAgent()


def fake_resume(_state, _api_key):
    return FakeAgent()


def sequential_picker(_record, remaining):
    return sequential_pick(remaining)


class ServeArgsTest(unittest.TestCase):
    def test_help_mentions_serve(self) -> None:
        self.assertIn("serve", HELP)
        self.assertIn("127.0.0.1", HELP)

    def test_parse_serve_defaults_to_localhost(self) -> None:
        parsed = parse_args(["serve"])
        self.assertFalse(parsed.parse_err)
        self.assertEqual(parsed.mode, "serve")
        self.assertEqual(parsed.host, "127.0.0.1")
        self.assertEqual(parsed.port, 8765)

    def test_parse_serve_host_port(self) -> None:
        parsed = parse_args(["serve", "--host", "127.0.0.1", "--port", "9000"])
        self.assertEqual(parsed.mode, "serve")
        self.assertEqual(parsed.host, "127.0.0.1")
        self.assertEqual(parsed.port, 9000)


class TokenFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = self.tmp.name

    def tearDown(self) -> None:
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.tmp.cleanup()

    def test_created_token_is_not_world_readable(self) -> None:
        token = ensure_web_token()
        path = default_token_path()
        self.assertTrue(path.is_file())
        self.assertEqual(len(token), 64)
        int(token, 16)
        mode = path.stat().st_mode
        self.assertEqual(mode & (stat.S_IRWXG | stat.S_IRWXO), 0)
        self.assertEqual(mode & stat.S_IRUSR, stat.S_IRUSR)

    def test_existing_world_readable_file_is_chmodded(self) -> None:
        path = default_token_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(TOKEN + "\n", encoding="utf-8")
        path.chmod(0o644)
        ensure_web_token()
        mode = path.stat().st_mode
        self.assertEqual(mode & (stat.S_IRWXG | stat.S_IRWXO), 0)


class WebApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = self.tmp.name
        self.cwd = Path(self.tmp.name) / "work"
        self.cwd.mkdir()
        app = create_app(
            token=TOKEN,
            create_agent=fake_create,
            resume_agent=fake_resume,
            api_key_fn=_test_api_key,
            picker_fn=sequential_picker,
        )
        from fastapi.testclient import TestClient

        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.tmp.cleanup()

    def test_health_needs_no_auth(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True})

    def test_sessions_without_auth_is_401(self) -> None:
        response = self.client.get("/api/sessions")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"ok": False})

    def test_login_wrong_token_is_401(self) -> None:
        response = self.client.post("/api/login", json={"token": "b" * 64})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"ok": False})
        self.assertNotIn("tdd_relay", response.cookies)

    def test_login_right_token_sets_cookie(self) -> None:
        response = self.client.post("/api/login", json={"token": TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True})
        self.assertEqual(response.cookies.get("tdd_relay"), TOKEN)
        header = response.headers.get("set-cookie", "")
        self.assertIn("HttpOnly", header)
        self.assertIn("samesite=lax", header.lower())
        self.assertNotIn("secure", header.lower())

    def test_cookie_post_without_csrf_is_403(self) -> None:
        login = self.client.post("/api/login", json={"token": TOKEN})
        self.assertEqual(login.status_code, 200)
        response = self.client.post("/api/sessions", json={"cwd": str(self.cwd)})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"ok": False})

    def test_bearer_skips_csrf(self) -> None:
        response = self.client.get(
            "/api/sessions",
            headers={"Authorization": "Bearer " + TOKEN},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"sessions": []})

    def test_cookie_origin_mismatch_is_401(self) -> None:
        self.client.post("/api/login", json={"token": TOKEN})
        response = self.client.get(
            "/api/me",
            headers={"Origin": "http://evil.example"},
        )
        self.assertEqual(response.status_code, 401)

    def test_query_token_is_forbidden(self) -> None:
        response = self.client.get(
            "/api/sessions?token=" + TOKEN,
            headers={"Authorization": "Bearer " + TOKEN},
        )
        self.assertEqual(response.status_code, 401)

    def test_post_message_appends_transcript_without_sdk(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={
                "Authorization": "Bearer " + TOKEN,
            },
        )
        self.assertEqual(created.status_code, 200)
        body = created.json()
        self.assertEqual(body["agent_id"], "bc-fake")
        self.assertTrue(body["messages"])
        self.assertEqual(body["messages"][0]["role"], "assistant")
        self.assertIn("증분 목표", body["messages"][0]["text"])
        session_id = body["id"]
        posted = self.client.post(
            f"/api/sessions/{session_id}/messages",
            json={"text": "5달러 곱하기 2를 하면 10달러가 된다"},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        self.assertEqual(posted.status_code, 200)
        payload = posted.json()
        self.assertFalse(payload["busy"])
        roles = [item["role"] for item in payload["messages"]]
        self.assertIn("user", roles)
        self.assertIn("assistant", roles)
        texts = [item["text"] for item in payload["messages"]]
        self.assertTrue(any("5달러 곱하기 2" in text for text in texts))
        self.assertTrue(any("테스트 목록" in text for text in texts))
        listed = self.client.get(
            f"/api/sessions/{session_id}",
            headers={"Authorization": "Bearer " + TOKEN},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()["messages"]), len(payload["messages"]))

    def test_events_require_auth_and_reject_query_token(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        missing = self.client.get(f"/api/sessions/{session_id}/events")
        self.assertEqual(missing.status_code, 401)
        query = self.client.get(
            f"/api/sessions/{session_id}/events?token=" + TOKEN,
        )
        self.assertEqual(query.status_code, 401)

    def test_empty_message_finishes_test_list(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        self.assertEqual(created.status_code, 200)
        session_id = created.json()["id"]
        headers = {"Authorization": "Bearer " + TOKEN}
        goal = self.client.post(
            f"/api/sessions/{session_id}/messages",
            json={"text": "5달러 곱하기 2를 하면 10달러가 된다"},
            headers=headers,
        )
        self.assertEqual(goal.status_code, 200)
        item = self.client.post(
            f"/api/sessions/{session_id}/messages",
            json={"text": "times two"},
            headers=headers,
        )
        self.assertEqual(item.status_code, 200)
        blank = self.client.post(
            f"/api/sessions/{session_id}/messages",
            json={"text": ""},
            headers=headers,
        )
        self.assertEqual(blank.status_code, 200)
        payload = blank.json()
        self.assertNotEqual(payload.get("error"), "gate_failed")
        texts = [item["text"] for item in payload["messages"]]
        self.assertTrue(any("첫 테스트" in text for text in texts))
        roles = [item["role"] for item in payload["messages"]]
        self.assertIn("user", roles)

    def test_open_drains_pending_gates(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        _plant_pending_test_gate(session_id, self.cwd)
        with patch("tdd_interview.engine.run_turn", return_value=0) as mocked:
            opened = self.client.get(
                f"/api/sessions/{session_id}",
                headers={"Authorization": "Bearer " + TOKEN},
            )
        self.assertEqual(opened.status_code, 200)
        self.assertTrue(mocked.called)
        restored = InterviewRecord.from_json(
            session_mod.load(session_id).interview
        )
        self.assertIn(GATE_TEST, restored.gates_fired)
        self.assertEqual(restored.assert_first, "amount == 10")

    def test_gate_failure_is_502_and_does_not_overwrite_answers(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        _plant_pending_test_gate(session_id, self.cwd)
        with patch("tdd_interview.engine.run_turn", return_value=2):
            posted = self.client.post(
                f"/api/sessions/{session_id}/messages",
                json={"text": "Dollar::times(int) -> Dollar"},
                headers={"Authorization": "Bearer " + TOKEN},
            )
        self.assertEqual(posted.status_code, 502)
        body = posted.json()
        self.assertEqual(body["ok"], False)
        self.assertEqual(body["error"], "gate_failed")
        self.assertTrue(body["messages"])
        self.assertTrue(
            any(item.get("text") == "Gate failed." for item in body["messages"])
        )
        restored = InterviewRecord.from_json(
            session_mod.load(session_id).interview
        )
        self.assertEqual(restored.assert_first, "amount == 10")
        self.assertEqual(restored.public_api, "")
        self.assertEqual(restored.gates_fired, [])

    def test_get_pending_gate_failure_is_502(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        _plant_pending_test_gate(session_id, self.cwd)
        with patch("tdd_interview.engine.run_turn", return_value=2):
            opened = self.client.get(
                f"/api/sessions/{session_id}",
                headers={"Authorization": "Bearer " + TOKEN},
            )
        self.assertEqual(opened.status_code, 502)
        body = opened.json()
        self.assertEqual(body["ok"], False)
        self.assertEqual(body["error"], "gate_failed")
        restored = InterviewRecord.from_json(
            session_mod.load(session_id).interview
        )
        self.assertEqual(restored.assert_first, "amount == 10")
        self.assertEqual(restored.gates_fired, [])

    def test_get_pending_gate_exception_is_502(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        _plant_pending_test_gate(session_id, self.cwd)
        with patch(
            "tdd_interview.engine.run_turn",
            side_effect=RuntimeError("drain boom"),
        ):
            opened = self.client.get(
                f"/api/sessions/{session_id}",
                headers={"Authorization": "Bearer " + TOKEN},
            )
        self.assertEqual(opened.status_code, 502)
        body = opened.json()
        self.assertEqual(body["ok"], False)
        self.assertEqual(body["error"], "gate_failed")
        restored = InterviewRecord.from_json(
            session_mod.load(session_id).interview
        )
        self.assertEqual(restored.assert_first, "amount == 10")
        self.assertEqual(restored.gates_fired, [])

    def test_slash_help_does_not_wait_on_pending_gate(self) -> None:
        created = self.client.post(
            "/api/sessions",
            json={"cwd": str(self.cwd)},
            headers={"Authorization": "Bearer " + TOKEN},
        )
        session_id = created.json()["id"]
        _plant_pending_test_gate(session_id, self.cwd)
        with patch("tdd_interview.engine.run_turn") as mocked:
            posted = self.client.post(
                f"/api/sessions/{session_id}/messages",
                json={"text": "/help"},
                headers={"Authorization": "Bearer " + TOKEN},
            )
        mocked.assert_not_called()
        self.assertEqual(posted.status_code, 200)
        body = posted.json()
        self.assertNotEqual(body.get("error"), "gate_failed")
        texts = [item["text"] for item in body["messages"]]
        self.assertTrue(any("/quit" in text for text in texts))
        self.assertEqual(
            InterviewRecord.from_json(
                session_mod.load(session_id).interview
            ).gates_fired,
            [],
        )


class SessionLockShieldTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = self.tmp.name
        self.cwd = Path(self.tmp.name) / "work"
        self.cwd.mkdir()
        self.app = create_app(
            token=TOKEN,
            create_agent=fake_create,
            resume_agent=fake_resume,
            api_key_fn=_test_api_key,
            picker_fn=sequential_picker,
        )

    async def asyncTearDown(self) -> None:
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.tmp.cleanup()

    async def test_cancelled_drain_does_not_overlap_worker(self) -> None:
        from httpx import ASGITransport, AsyncClient

        headers = {"Authorization": "Bearer " + TOKEN}
        transport = ASGITransport(app=self.app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            created = await client.post(
                "/api/sessions",
                json={"cwd": str(self.cwd)},
                headers=headers,
            )
            self.assertEqual(created.status_code, 200)
            session_id = created.json()["id"]
            _plant_pending_test_gate(session_id, self.cwd)

            entered = threading.Event()
            release = threading.Event()
            in_worker = 0
            max_in = 0
            count_lock = threading.Lock()

            def blocking_run_turn(*_args, **_kwargs):
                nonlocal in_worker, max_in
                with count_lock:
                    in_worker += 1
                    max_in = max(max_in, in_worker)
                entered.set()
                release.wait(timeout=5)
                with count_lock:
                    in_worker -= 1
                return 0

            with patch(
                "tdd_interview.engine.run_turn",
                side_effect=blocking_run_turn,
            ):
                first = asyncio.create_task(
                    client.get(
                        f"/api/sessions/{session_id}",
                        headers=headers,
                    )
                )
                await asyncio.to_thread(entered.wait, 5)
                self.assertTrue(entered.is_set())
                first.cancel()
                second = asyncio.create_task(
                    client.get(
                        f"/api/sessions/{session_id}",
                        headers=headers,
                    )
                )
                await asyncio.sleep(0.2)
                with count_lock:
                    self.assertEqual(in_worker, 1)
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await first
                second_resp = await asyncio.wait_for(second, timeout=5)
                self.assertEqual(second_resp.status_code, 200)
        self.assertEqual(max_in, 1)


def _plant_pending_test_gate(session_id: str, cwd: Path) -> None:
    state = session_mod.load(session_id)
    record = InterviewRecord(
        increment_goal="5달러 곱하기 2를 하면 10달러가 된다",
        test_list=["times"],
        test_list_done=True,
        first_test="times",
        assert_first="amount == 10",
        current_id="public_api",
        asked_ids=[
            "increment_goal",
            "test_list",
            "first_test",
            "assert_first",
            "public_api",
        ],
        gates_fired=[],
    )
    state.cwd = str(cwd)
    state.interview = record.to_json()
    session_mod.save(state)


def _test_api_key() -> str:
    return "test-key"


if __name__ == "__main__":
    unittest.main()
