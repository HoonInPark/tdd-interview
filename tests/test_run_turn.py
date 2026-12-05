from __future__ import annotations

import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tdd_interview.cli import (
    SEND_RETRY_ATTEMPTS,
    SEND_RETRY_BACKOFF_SEC,
    run_turn,
)

try:
    from cursor_sdk import AgentBusyError, CursorAgentError
except ImportError:
    AgentBusyError = None
    CursorAgentError = None


class FakeSleeper:
    def __init__(self) -> None:
        self.delays: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


class FakeRun:
    def __init__(self, run_id: str, messages: list[object], status: str) -> None:
        self.id = run_id
        self._messages = messages
        self._status = status

    def messages(self):
        return iter(self._messages)

    def wait(self):
        return SimpleNamespace(status=self._status, id=self.id)


class ScriptedAgent:
    def __init__(self, outcomes: list[object]) -> None:
        self.agent_id = "bc-test"
        self._outcomes = list(outcomes)
        self.send_count = 0
        self.prompts: list[str] = []

    def send(self, prompt: str):
        self.send_count += 1
        self.prompts.append(prompt)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def assistant(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        type="assistant",
        message=SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
        ),
    )


@unittest.skipIf(AgentBusyError is None, "cursor_sdk is not importable")
class RunTurnRetryTest(unittest.TestCase):
    def test_busy_then_success(self) -> None:
        agent = ScriptedAgent(
            [
                AgentBusyError("busy"),
                FakeRun("run-ok", [assistant("hello")], "completed"),
            ]
        )
        sleeper = FakeSleeper()
        chunks: list[str] = []
        with patch("sys.stderr", io.StringIO()) as err:
            code = run_turn(agent, "hi", on_text=chunks.append, sleeper=sleeper)
        self.assertEqual(code, 0)
        self.assertEqual(chunks, ["hello"])
        self.assertEqual(agent.send_count, 2)
        self.assertEqual(sleeper.delays, [SEND_RETRY_BACKOFF_SEC])
        self.assertIn("retry AgentBusyError", err.getvalue())
        self.assertIn("run=", err.getvalue())

    def test_empty_error_then_success(self) -> None:
        agent = ScriptedAgent(
            [
                FakeRun("run-empty", [], "error"),
                FakeRun("run-ok", [assistant("ready")], "completed"),
            ]
        )
        sleeper = FakeSleeper()
        chunks: list[str] = []
        with patch("sys.stderr", io.StringIO()) as err:
            code = run_turn(agent, "hi", on_text=chunks.append, sleeper=sleeper)
        self.assertEqual(code, 0)
        self.assertEqual(chunks, ["ready"])
        self.assertEqual(agent.send_count, 2)
        self.assertEqual(sleeper.delays, [SEND_RETRY_BACKOFF_SEC])
        self.assertIn("retry empty-error", err.getvalue())
        self.assertIn("run-empty", err.getvalue())

    def test_error_after_text_does_not_retry(self) -> None:
        agent = ScriptedAgent(
            [
                FakeRun("run-fail", [assistant("partial")], "error"),
                FakeRun("run-ok", [assistant("should not run")], "completed"),
            ]
        )
        sleeper = FakeSleeper()
        chunks: list[str] = []
        with patch("sys.stderr", io.StringIO()) as err:
            code = run_turn(agent, "hi", on_text=chunks.append, sleeper=sleeper)
        self.assertEqual(code, 2)
        self.assertEqual(chunks, ["partial"])
        self.assertEqual(agent.send_count, 1)
        self.assertEqual(sleeper.delays, [])
        self.assertIn("실행 실패: run-fail", err.getvalue())
        self.assertNotIn("retry empty-error", err.getvalue())

    def test_busy_backoff_stays_bounded(self) -> None:
        outcomes: list[object] = [
            AgentBusyError("busy") for _ in range(SEND_RETRY_ATTEMPTS)
        ]
        agent = ScriptedAgent(outcomes)
        sleeper = FakeSleeper()
        with patch("sys.stderr", io.StringIO()):
            code = run_turn(agent, "hi", sleeper=sleeper)
        self.assertEqual(code, 1)
        self.assertEqual(agent.send_count, SEND_RETRY_ATTEMPTS)
        expected = [
            SEND_RETRY_BACKOFF_SEC * (2**index)
            for index in range(SEND_RETRY_ATTEMPTS - 1)
        ]
        self.assertEqual(sleeper.delays, expected)

    def test_other_cursor_error_does_not_retry(self) -> None:
        agent = ScriptedAgent([CursorAgentError("auth")])
        sleeper = FakeSleeper()
        with patch("sys.stderr", io.StringIO()):
            code = run_turn(agent, "hi", sleeper=sleeper)
        self.assertEqual(code, 1)
        self.assertEqual(agent.send_count, 1)
        self.assertEqual(sleeper.delays, [])


if __name__ == "__main__":
    unittest.main()
