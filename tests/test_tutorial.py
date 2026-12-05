from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from tdd_interview.cli import HELP, interview_loop
from tdd_interview.picker import Pick
from tdd_interview.script import GATE_TEST, InterviewRecord
from tdd_interview.session import Session
from tdd_interview.todo import TodoBoard
from tdd_interview.tutorial import (
    TutorialViewer,
    cumulative_code,
    load_steps,
    next_index,
    parse_steps,
    prev_index,
    render_plaintext,
    run_tutorial,
    step_index,
)
from tdd_interview.tui import SlashCompleter


class FakeUI:
    def __init__(self, lines: list[str]):
        self.lines = list(lines)
        self.closed = 0
        self.reopened = 0
        self.system: list[str] = []
        self.assistant: list[str] = []

    def __enter__(self) -> "FakeUI":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read_line(self) -> str:
        if not self.lines:
            raise EOFError
        return self.lines.pop(0)

    def close(self, final: bool = False) -> None:
        self.closed += 1

    def reopen(self) -> None:
        self.reopened += 1

    def refresh(self) -> None:
        return None

    def print_assistant(self, text: str) -> None:
        self.assistant.append(text)

    def print_system(self, text: str) -> None:
        self.system.append(text)

    def set_busy(self, busy: bool) -> None:
        return None


def sequential_picker(_record: InterviewRecord, remaining: list[str]) -> Pick:
    return Pick(pace="slow", next_id=remaining[0])


class SlashTutorialTest(unittest.TestCase):
    def test_completer_yields_tutorial(self) -> None:
        from prompt_toolkit.document import Document

        completer = SlashCompleter()
        completions = [
            item.text
            for item in completer.get_completions(Document("/tu"), None)
        ]
        self.assertIn("/tutorial", completions)

    def test_help_mentions_tutorial(self) -> None:
        self.assertIn("/tutorial", HELP)


class IndexClampTest(unittest.TestCase):
    def test_next_index_clamps_at_last(self) -> None:
        self.assertEqual(next_index(0, 35), 1)
        self.assertEqual(next_index(34, 35), 34)
        self.assertEqual(next_index(99, 35), 34)
        self.assertEqual(next_index(-1, 35), 0)

    def test_prev_index_clamps_at_zero(self) -> None:
        self.assertEqual(prev_index(1), 0)
        self.assertEqual(prev_index(0), 0)
        self.assertEqual(prev_index(-3), 0)


class CumulativeCodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.steps = load_steps()

    def test_thirty_five_steps(self) -> None:
        self.assertEqual(len(self.steps), 35)
        self.assertEqual(self.steps[0].id, "todo_board_start")
        self.assertEqual(self.steps[-1].id, "money_retrospective")

    def test_mid_step_keeps_earlier_dollar_test_and_later_additions(self) -> None:
        idx = step_index(self.steps, "franc_test_red")
        parts = cumulative_code(self.steps, idx)
        blob = "\n".join(text for _kind, text, _new in parts)
        self.assertIn("testMultiplication", blob)
        self.assertIn("new Dollar", blob)
        self.assertIn("testFrancMultiplication", blob)
        self.assertIn("new Franc", blob)
        self.assertTrue(
            any("testFrancMultiplication" in text for _k, text, is_new in parts if is_new)
        )
        self.assertTrue(
            any(
                "testMultiplication" in text and not is_new
                for _k, text, is_new in parts
            )
        )

    def test_todo_wording_make_amount_private(self) -> None:
        idx = step_index(self.steps, "multiplication_fake_green")
        texts = [item.text for item in self.steps[idx].todos]
        self.assertIn("Make amount private", texts)
        self.assertNotIn("'Make amount private'", texts)
        self.assertNotIn('"Make amount private"', texts)

    def test_later_partial_class_is_member_patch(self) -> None:
        steps = parse_steps(
            [
                {
                    "id": "sum_reduce",
                    "title": "reduce",
                    "phase": "green",
                    "code": [
                        {
                            "kind": "IMPL",
                            "text": (
                                "class Sum {\n"
                                "  public Money reduce(Bank bank, String to) {\n"
                                "    return new Money(augend.amount, to);\n"
                                "  }\n"
                                "}"
                            ),
                        }
                    ],
                },
                {
                    "id": "sum_plus",
                    "title": "plus",
                    "phase": "green",
                    "code": [
                        {
                            "kind": "IMPL",
                            "text": (
                                "class Sum {\n"
                                "  public Expression plus(Expression addend) {\n"
                                "    return new Sum(this, addend);\n"
                                "  }\n"
                                "}"
                            ),
                        }
                    ],
                },
            ]
        )
        blob = "\n".join(text for _kind, text, _new in cumulative_code(steps, 1))
        self.assertIn("reduce", blob)
        self.assertIn("augend.amount", blob)
        self.assertIn("plus", blob)

    def test_late_steps_keep_earlier_type_members(self) -> None:
        for step_id in (
            "sum_plus_money_green",
            "sum_times_green",
            "money_retrospective",
        ):
            with self.subTest(step_id=step_id):
                idx = step_index(self.steps, step_id)
                parts = cumulative_code(self.steps, idx)
                blob = "\n".join(text for _kind, text, _new in parts)
                self.assertIn("augend.reduce", blob)
                self.assertIn("Expression plus", blob)
                self.assertIn("reduce(Expression source", blob)
                self.assertIn("static Money dollar", blob)
                self.assertIn("times(int multiplier)", blob)
                self.assertIn("equals(Object", blob)


class TutorialViewerTest(unittest.TestCase):
    def test_application_layout_builds(self) -> None:
        from prompt_toolkit.input import create_pipe_input
        from prompt_toolkit.output import DummyOutput

        viewer = TutorialViewer()
        with create_pipe_input() as pipe:
            app = viewer._build_app(input=pipe, output=DummyOutput())
        header = "".join(text for _, text in viewer.header_fragments())
        todos = "".join(text for _, text in viewer.todo_fragments())
        self.assertIn("켄트 벡 Money 예제", header)
        self.assertIn("1 / 35", header)
        self.assertIn("[ ] $5 * 2 = $10", todos)
        self.assertTrue(app.full_screen)

    def test_non_tty_prints_plaintext(self) -> None:
        captured = io.StringIO()
        with patch("tdd_interview.tutorial.tui.is_tty", return_value=False):
            with redirect_stdout(captured):
                run_tutorial()
        text = captured.getvalue()
        self.assertIn("켄트 벡 Money 예제", text)
        self.assertIn("[ ] $5 + 10 CHF = $10 if rate is 2:1", text)
        self.assertIn("[ ] $5 * 2 = $10", text)
        self.assertIn("벡은 코드보다 목록을 먼저 만든다.", text)

    def test_plaintext_includes_cumulative_code(self) -> None:
        steps = load_steps()
        idx = step_index(steps, "equality_test_red")
        text = render_plaintext(steps, idx)
        self.assertIn("testMultiplication", text)
        self.assertIn("Dollar five = new Dollar(5)", text)
        self.assertIn("testEquality", text)
        self.assertIn("assertTrue(new Dollar(5).equals", text)


class InterviewTutorialHookTest(unittest.TestCase):
    def test_tutorial_never_calls_agent(self) -> None:
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
        )
        sent: list[str] = []

        class Agent:
            def send(self, prompt: str) -> None:
                sent.append(prompt)
                raise AssertionError("agent must not receive /tutorial")

        fake = FakeUI(["/tutorial"])
        ran: list[bool] = []
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
            patch(
                "tdd_interview.cli.tutorial.run_tutorial",
                side_effect=lambda: ran.append(True),
            ),
        ):
            code, nxt = interview_loop(Agent(), state, None)
        self.assertEqual(ran, [True])
        self.assertEqual(sent, [])
        self.assertEqual(fake.closed, 1)
        self.assertEqual(fake.reopened, 1)
        self.assertEqual(code, 1)
        self.assertIsNone(nxt)

    def test_tutorial_reopens_ui_when_viewer_raises(self) -> None:
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
        )

        class Agent:
            def send(self, prompt: str) -> None:
                raise AssertionError("agent must not receive /tutorial")

        fake = FakeUI(["/tutorial"])
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
            patch(
                "tdd_interview.cli.tutorial.run_tutorial",
                side_effect=RuntimeError("viewer failed"),
            ),
        ):
            with self.assertRaises(RuntimeError):
                interview_loop(Agent(), state, None)
        self.assertEqual(fake.closed, 1)
        self.assertEqual(fake.reopened, 1)

    def test_tutorial_with_args_does_not_reach_agent(self) -> None:
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
        )
        sent: list[str] = []

        class Agent:
            agent_id = "a1"

            def send(self, prompt: str) -> None:
                sent.append(prompt)
                raise AssertionError("agent must not receive /tutorial please")

        fake = FakeUI(["/tutorial please"])
        ran: list[bool] = []
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
            patch(
                "tdd_interview.cli.tutorial.run_tutorial",
                side_effect=lambda: ran.append(True),
            ),
        ):
            code, nxt = interview_loop(
                Agent(),
                state,
                None,
                picker_fn=sequential_picker,
            )
        self.assertEqual(ran, [])
        self.assertEqual(sent, [])
        self.assertEqual(code, 1)
        self.assertIsNone(nxt)
        self.assertTrue(any("증분 목표" in text for text in fake.assistant))
        self.assertTrue(any("테스트 목록" in text for text in fake.assistant))


class InterviewLoopScriptTest(unittest.TestCase):
    def test_ordinary_answer_does_not_call_agent(self) -> None:
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
        )
        sent: list[str] = []

        class Agent:
            def send(self, prompt: str) -> None:
                sent.append(prompt)
                raise AssertionError("ordinary answers must not call the agent")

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
                Agent(),
                state,
                "must not be sent as the first turn",
                picker_fn=sequential_picker,
            )
        self.assertEqual(sent, [])
        self.assertEqual(code, 1)
        self.assertIsNone(nxt)
        self.assertTrue(any("증분 목표" in text for text in fake.assistant))

    def test_quit_summarizes_locally(self) -> None:
        record = InterviewRecord(
            increment_goal="5달러 곱하기 2를 하면 10달러가 된다",
            current_id="test_list",
        )
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
            interview=record.to_json(),
        )
        sent: list[str] = []

        class Agent:
            def send(self, prompt: str) -> None:
                sent.append(prompt)
                raise AssertionError("/quit must not call the agent")

        fake = FakeUI(["/quit"])
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
        ):
            code, nxt = interview_loop(Agent(), state, None)
        self.assertEqual(sent, [])
        self.assertEqual(code, 0)
        self.assertIsNone(nxt)
        self.assertTrue(any("인터뷰 요약" in text for text in fake.assistant))
        self.assertTrue(state.completed)

    def test_test_gate_sends_one_focused_turn(self) -> None:
        record = InterviewRecord(
            increment_goal="5달러 곱하기 2를 하면 10달러가 된다",
            test_list=["times"],
            test_list_done=True,
            first_test="times",
            current_id="assert_first",
            asked_ids=["increment_goal", "test_list", "first_test", "assert_first"],
        )
        state = Session(
            id="s1",
            agent_id="a1",
            cwd="/tmp/x",
            updated_at="2026-01-01T00:00:00Z",
            completed=False,
            summary="t",
            interview=record.to_json(),
        )
        sent: list[str] = []

        class Run:
            id = "r1"

            def messages(self):
                return []

            def wait(self):
                return type("Result", (), {"status": "ok", "id": "r1"})()

        class Agent:
            agent_id = "a1"

            def send(self, prompt: str) -> Run:
                sent.append(prompt)
                return Run()

        fake = FakeUI(["result.amount == 10"])
        board = TodoBoard(project="cwd:/tmp/x", cwd="/tmp/x")
        with (
            patch("tdd_interview.cli.todo.load_board", return_value=board),
            patch("tdd_interview.cli.todo.project_label", return_value="x"),
            patch("tdd_interview.cli.todo.save_board"),
            patch("tdd_interview.cli.session.save"),
            patch("tdd_interview.cli.tui.InterviewUI", return_value=fake),
        ):
            code, nxt = interview_loop(
                Agent(),
                state,
                None,
                picker_fn=sequential_picker,
            )
        self.assertEqual(len(sent), 1)
        self.assertIn("GATE: Launch " + GATE_TEST, sent[0])
        self.assertIn("first_test: times", sent[0])
        self.assertIn("assert_first: result.amount == 10", sent[0])
        self.assertNotIn("Ask the first question", sent[0])
        self.assertEqual(code, 1)
        self.assertIsNone(nxt)


if __name__ == "__main__":
    unittest.main()
