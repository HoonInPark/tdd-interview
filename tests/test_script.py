from __future__ import annotations

import unittest

from unittest.mock import patch

from tdd_interview.cli import interview_loop
from tdd_interview.picker import Pick
from tdd_interview.script import (
    GATE_BRIEF,
    GATE_GREEN,
    GATE_REFACTOR,
    GATE_TEST,
    GREEN_STRATEGY_OPTIONS,
    QUESTION_IDS,
    InterviewRecord,
    answerable_remaining_ids,
    format_question,
    is_accepted_green_strategy,
    pending_gates,
    submit,
)
from tdd_interview.session import Session
from tdd_interview.todo import TodoBoard
from tests.test_tutorial import FakeUI


class BankTest(unittest.TestCase):
    def test_bank_ids_in_order(self) -> None:
        self.assertEqual(
            QUESTION_IDS,
            (
                "increment_goal",
                "test_list",
                "first_test",
                "assert_first",
                "public_api",
                "green_strategy",
                "refactor_debt",
                "out_of_scope",
                "implementation_constraints",
                "non_test_artifacts",
            ),
        )

    def test_increment_goal_text(self) -> None:
        text = format_question("increment_goal")
        self.assertIn("증분 목표", text)
        self.assertIn("지금 만들 한 조각", text)
        self.assertIn("5달러 곱하기 2를 하면 10달러가 된다", text)


class TestListSubmitTest(unittest.TestCase):
    def test_blank_line_on_empty_list_stays(self) -> None:
        record = InterviewRecord(current_id="test_list")
        result = submit(record, "  ")
        self.assertFalse(result.accepted)
        self.assertEqual(record.test_list, [])
        self.assertFalse(record.test_list_done)
        self.assertEqual(record.remaining_ids()[0], "increment_goal")

    def test_non_empty_lines_append_blank_finishes(self) -> None:
        record = InterviewRecord(
            increment_goal="5달러 곱하기 2를 하면 10달러가 된다",
            current_id="test_list",
        )
        self.assertFalse(submit(record, "times").accepted)
        self.assertFalse(submit(record, "equals").accepted)
        self.assertEqual(record.test_list, ["times", "equals"])
        self.assertFalse(record.test_list_done)
        self.assertIn("test_list", record.remaining_ids())
        self.assertTrue(submit(record, "").accepted)
        self.assertTrue(record.test_list_done)
        self.assertNotIn("test_list", record.remaining_ids())


class FirstTestSubmitTest(unittest.TestCase):
    def test_must_match_list_name(self) -> None:
        record = InterviewRecord(
            increment_goal="goal",
            test_list=["times", "equals"],
            test_list_done=True,
            current_id="first_test",
        )
        result = submit(record, "missing")
        self.assertFalse(result.accepted)
        self.assertIn("1. times", result.extra)
        self.assertIn("2. equals", result.extra)
        self.assertEqual(record.first_test, "")
        ok = submit(record, "times")
        self.assertTrue(ok.accepted)
        self.assertEqual(record.first_test, "times")


class GreenStrategySubmitTest(unittest.TestCase):
    def test_accepts_known_prefixes(self) -> None:
        prefixes = (
            "fake it — 상수를 반환",
            "Fake It until green",
            "obvious implementation because it is clear",
            "triangulation after a second example",
            "가짜로 구현하기: 10을 반환",
            "명백한 구현으로 곱셈",
            "삼각측량으로 일반화",
        )
        for answer in prefixes:
            record = InterviewRecord(current_id="green_strategy")
            result = submit(record, answer)
            self.assertTrue(result.accepted, answer)
            self.assertEqual(record.green_strategy, answer)

    def test_rejects_unknown_strategy(self) -> None:
        record = InterviewRecord(current_id="green_strategy")
        result = submit(record, "그냥 구현")
        self.assertFalse(result.accepted)
        self.assertEqual(result.extra, GREEN_STRATEGY_OPTIONS)
        self.assertFalse(is_accepted_green_strategy("그냥 구현"))


class RemainingOrderTest(unittest.TestCase):
    def test_sequential_remaining_after_increment_goal(self) -> None:
        record = InterviewRecord()
        self.assertEqual(record.remaining_ids()[0], "increment_goal")
        self.assertTrue(submit(record, "5달러 곱하기 2를 하면 10달러가 된다").accepted)
        self.assertEqual(
            record.remaining_ids(),
            [
                "test_list",
                "first_test",
                "assert_first",
                "public_api",
                "green_strategy",
                "refactor_debt",
                "out_of_scope",
                "implementation_constraints",
                "non_test_artifacts",
            ],
        )

    def test_empty_required_stays(self) -> None:
        record = InterviewRecord(current_id="increment_goal")
        self.assertFalse(submit(record, "   ").accepted)
        self.assertEqual(record.increment_goal, "")
        self.assertEqual(record.remaining_ids()[0], "increment_goal")


class FirstTestAnswerableTest(unittest.TestCase):
    def test_picker_cannot_stick_on_unanswerable_first_test(self) -> None:
        record = InterviewRecord()
        self.assertTrue(
            submit(record, "5달러 곱하기 2를 하면 10달러가 된다").accepted
        )
        remaining = record.remaining_ids()
        self.assertIn("test_list", remaining)
        self.assertIn("first_test", remaining)
        answerable = answerable_remaining_ids(record)
        self.assertIn("test_list", answerable)
        self.assertNotIn("first_test", answerable)

        def first_test_picker(_record: InterviewRecord, _remaining: list[str]) -> Pick:
            return Pick(pace="fast", next_id="first_test")

        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
        )
        fake = FakeUI(["5달러 곱하기 2를 하면 10달러가 된다"])
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
        ):
            code, nxt = interview_loop(
                object(),
                state,
                None,
                picker_fn=first_test_picker,
            )
        self.assertEqual(code, 1)
        self.assertIsNone(nxt)
        restored = InterviewRecord.from_json(state.interview)
        self.assertEqual(restored.current_id, "test_list")
        self.assertTrue(any("테스트 목록" in text for text in fake.assistant))
        self.assertFalse(any("첫 테스트 선택" in text for text in fake.assistant))


class GateTest(unittest.TestCase):
    def test_tdd_test_when_first_and_assert_filled(self) -> None:
        record = InterviewRecord(
            first_test="times",
            assert_first="amount == 10",
        )
        self.assertEqual(pending_gates(record), [GATE_TEST])
        record.public_api = "Dollar::times(int) -> Dollar"
        self.assertEqual(pending_gates(record), [GATE_TEST])

    def test_tdd_green_requires_test_gate(self) -> None:
        record = InterviewRecord(green_strategy="fake it — 상수")
        self.assertEqual(pending_gates(record), [])
        record.first_test = "times"
        record.assert_first = "amount == 10"
        self.assertEqual(pending_gates(record), [GATE_TEST, GATE_GREEN])
        record.gates_fired = [GATE_TEST]
        self.assertEqual(pending_gates(record), [GATE_GREEN])

    def test_tdd_refactor_skips_none(self) -> None:
        record = InterviewRecord(
            refactor_debt="없음",
            gates_fired=[GATE_TEST, GATE_GREEN],
        )
        self.assertEqual(pending_gates(record), [])
        record.refactor_debt = "None"
        self.assertEqual(pending_gates(record), [])
        record.refactor_debt = "상수와 로직 중복"
        self.assertEqual(pending_gates(record), [GATE_REFACTOR])

    def test_tdd_brief_once_when_constraints_or_artifacts(self) -> None:
        record = InterviewRecord(implementation_constraints="C++17, gtest")
        self.assertEqual(pending_gates(record), [GATE_BRIEF])
        record.gates_fired = [GATE_BRIEF]
        record.non_test_artifacts = "CMakeLists.txt"
        self.assertEqual(pending_gates(record), [])


class SessionInterviewFieldTest(unittest.TestCase):
    def test_old_session_without_interview_loads(self) -> None:
        loaded = Session.from_json(
            {
                "id": "s1",
                "agent_id": "bc-1",
                "cwd": "/tmp/x",
                "updated_at": "2026-01-01T00:00:00Z",
                "completed": False,
                "summary": "t",
            }
        )
        self.assertEqual(loaded.interview, {})
        record = InterviewRecord.from_json(loaded.interview)
        self.assertEqual(record.current_id, "increment_goal")
        self.assertEqual(record.remaining_ids()[0], "increment_goal")

    def test_round_trip_interview(self) -> None:
        record = InterviewRecord(
            increment_goal="goal",
            current_id="test_list",
            asked_ids=["increment_goal"],
            last_pace="fast",
            gates_fired=[GATE_TEST],
        )
        state = Session(
            id="s1",
            agent_id="bc-1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
            interview=record.to_json(),
        )
        again = Session.from_json(state.to_json())
        restored = InterviewRecord.from_json(again.interview)
        self.assertEqual(restored.increment_goal, "goal")
        self.assertEqual(restored.current_id, "test_list")
        self.assertEqual(restored.last_pace, "fast")
        self.assertEqual(restored.gates_fired, [GATE_TEST])


if __name__ == "__main__":
    unittest.main()
