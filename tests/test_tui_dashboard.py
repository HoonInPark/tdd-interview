from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout

from tdd_interview.todo import TodoBoard
from tdd_interview.tui import InterviewUI, SlashCompleter


class InterviewUITest(unittest.TestCase):
    def test_non_tty_prints_open_and_done(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("$5 + 10 CHF = $10 if rate is 2:1")
        board.add("$5 * 2 = $10")
        board.complete("$5 * 2 = $10")
        ui = InterviewUI(board, "money")
        ui.live = False
        captured = io.StringIO()
        with redirect_stdout(captured):
            ui.__enter__()
        text = captured.getvalue()
        self.assertIn("To-do · money", text)
        self.assertIn("해야 할 것", text)
        self.assertIn("완료", text)
        self.assertIn("[ ] $5 + 10 CHF = $10 if rate is 2:1", text)
        self.assertIn("[x] $5 * 2 = $10", text)

    def test_application_layout_builds(self) -> None:
        from prompt_toolkit.input import create_pipe_input
        from prompt_toolkit.output import DummyOutput

        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("Make amount private")
        ui = InterviewUI(board, "money")
        with create_pipe_input() as pipe:
            app = ui._build_app(input=pipe, output=DummyOutput())
        fragments = ui._todo_fragments()
        blob = "".join(text for _, text in fragments)
        self.assertIn("해야 할 것", blob)
        self.assertIn("Make amount private", blob)
        self.assertTrue(app.full_screen)


class SlashCompleterTest(unittest.TestCase):
    def test_todo_subcommands(self) -> None:
        from prompt_toolkit.document import Document

        completer = SlashCompleter()
        completions = [
            item.text
            for item in completer.get_completions(Document("/todo"), None)
        ]
        self.assertIn("/todo add ", completions)
        self.assertIn("/todo done ", completions)

    def test_tutorial_command(self) -> None:
        from prompt_toolkit.document import Document

        completer = SlashCompleter()
        completions = [
            item.text
            for item in completer.get_completions(Document("/"), None)
        ]
        self.assertIn("/tutorial", completions)


if __name__ == "__main__":
    unittest.main()
