from __future__ import annotations

import unittest

from tdd_interview import prompts
from tdd_interview.cli import start_prompt

try:
    from tdd_interview.agents import worker_definitions
except ImportError:
    worker_definitions = None


class WorkerRegistryTest(unittest.TestCase):
    @unittest.skipIf(worker_definitions is None, "cursor_sdk is not importable")
    def test_worker_definitions_include_four_named_workers(self) -> None:
        names = set(worker_definitions())
        self.assertEqual(
            names,
            {"tdd-brief", "tdd-test", "tdd-green", "tdd-refactor"},
        )


class RefactorPromptTest(unittest.TestCase):
    def test_refactor_prompt_forbids_new_tests_and_behavior_change(self) -> None:
        text = prompts.REFACTOR
        self.assertTrue(text.strip())
        self.assertIn("Do not write new tests or a test runner", text)
        self.assertIn("If a test fails, you changed behavior", text)
        self.assertIn(
            "Invent extra cleanup, new features, or unrelated refactors",
            text,
        )


class SupervisorPolicyTest(unittest.TestCase):
    def test_start_prompt_requires_remove_duplication_step(self) -> None:
        text = start_prompt("/tmp/money")
        self.assertIn("tdd-refactor", text)
        self.assertIn("Remove-duplication is a required process step", text)
        self.assertIn(
            "Do not skip the step because the duplication looks obvious or small",
            text,
        )
        self.assertIn("Do not fold the work into tdd-brief or tdd-green", text)


if __name__ == "__main__":
    unittest.main()
