from __future__ import annotations

import os
import tempfile
import unittest

from tdd_interview.cli import start_prompt
from tdd_interview.todo import (
    TodoBoard,
    apply_protocol,
    as_fence,
    handle_todo_command,
    load_board,
    project_id,
    project_label,
    render_board,
    save_board,
)


class ProjectIdentityTest(unittest.TestCase):
    def test_same_repo_shares_a_project(self) -> None:
        left = project_id("/tmp/a", "https://github.com/kent/money")
        right = project_id("/tmp/b", "https://github.com/kent/money.git")
        self.assertEqual(left, right)

    def test_without_repo_cwd_is_the_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(project_id(tmp), project_id(tmp + "/."))

    def test_different_repos_are_different_projects(self) -> None:
        self.assertNotEqual(
            project_id("/tmp/a", "https://github.com/kent/money"),
            project_id("/tmp/a", "https://github.com/kent/xunit"),
        )

    def test_label_prefers_repo_name(self) -> None:
        self.assertEqual(
            project_label("/home/me/src", "https://github.com/kent/money"),
            "money",
        )


class TodoBoardTest(unittest.TestCase):
    def test_add_then_complete_keeps_both_visible(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("$5 * 2 = $10")
        board.add("Make amount private")
        board.complete("$5 * 2 = $10")
        text = render_board(board)
        self.assertIn("해야 할 것", text)
        self.assertIn("완료", text)
        self.assertIn("[ ] Make amount private", text)
        self.assertIn("[x] $5 * 2 = $10", text)
        self.assertIn("1.", text)
        self.assertIn("2.", text)

    def test_complete_by_display_number(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("first")
        board.add("second")
        item = board.complete("1")
        self.assertIsNotNone(item)
        self.assertEqual(item.text, "first")
        self.assertTrue(item.done)

    def test_unknown_item_is_not_completed(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("only")
        self.assertIsNone(board.complete("missing"))
        self.assertFalse(board.items[0].done)


class ProtocolTest(unittest.TestCase):
    def test_snapshot_fence_replaces_the_board(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("old leftover")
        visible, changed = apply_protocol(
            board,
            "다음 항목부터 가겠습니다.\n"
            "```todo\n"
            "[ ] $5 + 10 CHF = $10 if rate is 2:1\n"
            "[x] $5 * 2 = $10\n"
            "```\n"
            "어떤 테스트를 명세할까요?",
        )
        self.assertTrue(changed)
        self.assertIn("어떤 테스트를 명세할까요?", visible)
        self.assertNotIn("```todo", visible)
        self.assertEqual(
            [(item.text, item.done) for item in board.items],
            [
                ("$5 + 10 CHF = $10 if rate is 2:1", False),
                ("$5 * 2 = $10", True),
            ],
        )

    def test_incremental_tags_add_and_complete(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        visible, changed = apply_protocol(
            board,
            "적어둡니다 [[todo:+ Dollar side-effects?]] "
            "그리고 [[todo:+ $5 * 2 = $10]]",
        )
        self.assertTrue(changed)
        self.assertNotIn("[[todo:", visible)
        apply_protocol(board, "됐습니다 [[todo:x $5 * 2 = $10]]")
        self.assertTrue(board.items[1].done)
        self.assertFalse(board.items[0].done)

    def test_checkmark_lines_in_fence(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        apply_protocol(
            board,
            "```todo\n"
            "✔ $5 * 2 = $10\n"
            "• Money rounding?\n"
            "```\n",
        )
        self.assertTrue(board.items[0].done)
        self.assertEqual(board.items[0].text, "$5 * 2 = $10")
        self.assertFalse(board.items[1].done)
        self.assertEqual(board.items[1].text, "Money rounding?")


class CommandTest(unittest.TestCase):
    def setUp(self) -> None:
        self.board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")

    def test_non_todo_command_is_ignored(self) -> None:
        self.assertIsNone(handle_todo_command(self.board, "테스트: 5달러 * 2"))
        self.assertIsNone(handle_todo_command(self.board, "/todone 1"))
        self.assertIsNone(handle_todo_command(self.board, "/help"))

    def test_add_and_done(self) -> None:
        notice = handle_todo_command(self.board, "/todo add $5 * 2 = $10")
        self.assertIsNotNone(notice)
        self.assertEqual(self.board.items[0].text, "$5 * 2 = $10")
        handle_todo_command(self.board, "/todo done 1")
        self.assertTrue(self.board.items[0].done)

    def test_undone(self) -> None:
        handle_todo_command(self.board, "/todo add keep")
        handle_todo_command(self.board, "/todo done keep")
        handle_todo_command(self.board, "/todo undone keep")
        self.assertFalse(self.board.items[0].done)

    def test_help_does_not_change_items(self) -> None:
        notice = handle_todo_command(self.board, "/todo")
        self.assertIn("/todo add", notice or "")
        self.assertEqual(self.board.items, [])


class PersistenceTest(unittest.TestCase):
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

    def test_same_project_reloads_across_sessions(self) -> None:
        board = load_board("/work/money", "https://github.com/kent/money")
        board.add("$5 * 2 = $10")
        board.complete("$5 * 2 = $10")
        save_board(board)
        again = load_board("/other/checkout", "https://github.com/kent/money.git")
        self.assertEqual(len(again.items), 1)
        self.assertTrue(again.items[0].done)
        self.assertEqual(again.items[0].text, "$5 * 2 = $10")

    def test_other_project_stays_empty(self) -> None:
        board = load_board("/work/money", "https://github.com/kent/money")
        board.add("only money")
        save_board(board)
        other = load_board("/work/xunit", "https://github.com/kent/xunit")
        self.assertEqual(other.items, [])

    def test_fence_round_trip(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("open item")
        board.add("done item")
        board.complete("done item")
        text = as_fence(board)
        self.assertIn("```todo", text)
        copy = TodoBoard(project="cwd:/tmp/copy", cwd="/tmp/copy")
        apply_protocol(copy, text)
        self.assertEqual(
            [(item.text, item.done) for item in copy.items],
            [("open item", False), ("done item", True)],
        )


class StartPromptTest(unittest.TestCase):
    def test_includes_existing_board(self) -> None:
        board = TodoBoard(project="cwd:/tmp/money", cwd="/tmp/money")
        board.add("$5 * 2 = $10")
        text = start_prompt("/tmp/money", board=board)
        self.assertIn("```todo", text)
        self.assertIn("$5 * 2 = $10", text)
        self.assertIn("to-do dashboard", text.lower())


if __name__ == "__main__":
    unittest.main()
