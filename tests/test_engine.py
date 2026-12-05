from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tdd_interview import session as session_mod
from tdd_interview.engine import handle_line
from tdd_interview.script import InterviewRecord


class FakeAgent:
    agent_id = "bc-fake"

    def send(self, prompt: str) -> None:
        raise AssertionError("slash commands must not launch gates")


class HandleLineCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = self.tmp.name
        self.cwd = Path(self.tmp.name) / "work"
        self.cwd.mkdir()
        self.state = session_mod.create(str(self.cwd), runtime="cloud")
        _plant_pending_test_gate(self.state.id, self.cwd)
        self.state = session_mod.load(self.state.id)

    def tearDown(self) -> None:
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.tmp.cleanup()

    def test_help_skips_pending_gates(self) -> None:
        with patch("tdd_interview.engine.run_turn") as mocked:
            result = handle_line(self.state, FakeAgent(), "/help")
        mocked.assert_not_called()
        self.assertEqual(result.code, 0)
        self.assertFalse(result.done)
        texts = [item["text"] for item in result.messages]
        self.assertTrue(any("/quit" in text for text in texts))
        self.assertEqual(_loaded_record(self.state.id).gates_fired, [])

    def test_quit_skips_pending_gates(self) -> None:
        with patch("tdd_interview.engine.run_turn") as mocked:
            result = handle_line(self.state, FakeAgent(), "/quit")
        mocked.assert_not_called()
        self.assertEqual(result.code, 0)
        self.assertTrue(result.done)
        self.assertTrue(session_mod.load(self.state.id).completed)
        self.assertEqual(_loaded_record(self.state.id).gates_fired, [])

    def test_todo_skips_pending_gates(self) -> None:
        with patch("tdd_interview.engine.run_turn") as mocked:
            result = handle_line(self.state, FakeAgent(), "/todo add keep lock free")
        mocked.assert_not_called()
        self.assertEqual(result.code, 0)
        texts = [item["text"] for item in result.messages]
        self.assertTrue(any("추가:" in text for text in texts))
        self.assertEqual(_loaded_record(self.state.id).gates_fired, [])

    def test_tutorial_and_resume_skip_pending_gates(self) -> None:
        with patch("tdd_interview.engine.run_turn") as mocked:
            tutorial = handle_line(self.state, FakeAgent(), "/tutorial")
            resume = handle_line(self.state, FakeAgent(), "/resume")
        mocked.assert_not_called()
        self.assertEqual(tutorial.code, 0)
        self.assertEqual(resume.code, 0)
        self.assertEqual(_loaded_record(self.state.id).gates_fired, [])

    def test_answer_still_waits_on_pending_gates(self) -> None:
        with patch("tdd_interview.engine.run_turn", return_value=2) as mocked:
            result = handle_line(
                self.state,
                FakeAgent(),
                "Dollar::times(int) -> Dollar",
            )
        self.assertTrue(mocked.called)
        self.assertEqual(result.code, 2)
        restored = _loaded_record(self.state.id)
        self.assertEqual(restored.public_api, "")
        self.assertEqual(restored.assert_first, "amount == 10")
        self.assertEqual(restored.gates_fired, [])


def _loaded_record(session_id: str) -> InterviewRecord:
    return InterviewRecord.from_json(session_mod.load(session_id).interview)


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


if __name__ == "__main__":
    unittest.main()
