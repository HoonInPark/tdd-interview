from __future__ import annotations

import unittest

from tdd_interview import prompts
from tdd_interview.cli import start_prompt

try:
    from tdd_interview.agents import worker_definitions
except ImportError:
    worker_definitions = None


def _model_params(model: object) -> dict[str, str]:
    params = getattr(model, "params", None) or ()
    return {str(getattr(item, "id", "")): str(getattr(item, "value", "")) for item in params}


class WorkerRegistryTest(unittest.TestCase):
    @unittest.skipIf(worker_definitions is None, "cursor_sdk is not importable")
    def test_worker_definitions_include_four_named_workers(self) -> None:
        names = set(worker_definitions())
        self.assertEqual(
            names,
            {"tdd-brief", "tdd-test", "tdd-green", "tdd-refactor"},
        )

    @unittest.skipIf(worker_definitions is None, "cursor_sdk is not importable")
    def test_tdd_green_description_mentions_newly_specified_tests(self) -> None:
        desc = worker_definitions()["tdd-green"].description
        self.assertIn("newly specified tests", desc)
        self.assertNotIn("all other existing", desc)

    @unittest.skipIf(worker_definitions is None, "cursor_sdk is not importable")
    def test_all_workers_share_same_model(self) -> None:
        defs = worker_definitions()
        models = [defn.model for defn in defs.values()]
        first = models[0]
        for model in models[1:]:
            self.assertIs(model, first)

    @unittest.skipIf(worker_definitions is None, "cursor_sdk is not importable")
    def test_worker_default_model_is_grok_high_fast(self) -> None:
        model = worker_definitions()["tdd-brief"].model
        self.assertEqual(getattr(model, "id", ""), "grok-4.6")
        params = _model_params(model)
        self.assertEqual(params.get("effort"), "high")
        self.assertEqual(params.get("fast"), "true")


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


class GreenPromptTest(unittest.TestCase):
    def test_green_prompt_makes_newly_specified_tests_pass(self) -> None:
        text = prompts.GREEN
        self.assertIn("newly specified tests pass", text)
        self.assertIn("named strategy", text)
        self.assertNotIn("Leaving them red is correct", text)


class BriefPromptTest(unittest.TestCase):
    def test_brief_prompt_forbids_behavior_that_makes_red_pass(self) -> None:
        text = prompts.BRIEF
        self.assertIn("write logic that would make a red test pass", text)
        self.assertIn("no behavior", text)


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

    def test_start_prompt_requires_red_checkpoint_before_green(self) -> None:
        text = start_prompt("/tmp/money")
        self.assertIn("Never launch tdd-green before the user has seen red", text)
        self.assertIn("make the newly specified tests pass", text)
        self.assertIn("fake it / obvious implementation / triangulation", text)

    def test_start_prompt_launches_named_workers_via_task_on_cloud(self) -> None:
        text = start_prompt("/tmp/money")
        supervisor = prompts.SUPERVISOR
        for name in ("tdd-brief", "tdd-test", "tdd-green", "tdd-refactor"):
            self.assertIn(name, text)
            self.assertIn(name, supervisor)
        self.assertIn("Task tool", text)
        self.assertIn("Task tool", supervisor)
        self.assertIn("subagent_type", text)
        self.assertIn("subagent_type", supervisor)
        self.assertIn("Always invoke Task", text)
        self.assertIn("Always invoke Task", supervisor)
        self.assertIn("retry once with the same exact type", text)
        self.assertIn("retry once with the same exact type", supervisor)
        self.assertIn("resume that id with Task", text)
        self.assertIn("resume that id with Task", supervisor)
        self.assertIn("stop before a Task invocation", text)
        self.assertIn("stop before a Task invocation", supervisor)
        self.assertIn("generalPurpose", text)
        self.assertIn("generalPurpose", supervisor)
        self.assertIn("last-resort fallback", text)
        self.assertIn("last-resort fallback", supervisor)
        self.assertIn("exact named type plus one retry / resume have failed", text)
        self.assertIn("exact named type plus one retry / resume have failed", supervisor)
        self.assertIn("worker brief was applied via generalPurpose fallback", text)
        self.assertIn("worker brief was applied via generalPurpose fallback", supervisor)
        self.assertIn(
            "Do not stop the interview solely because the named type was rejected",
            text,
        )
        self.assertIn(
            "Do not stop the interview solely because the named type was rejected",
            supervisor,
        )
        self.assertIn("explore", text)
        self.assertIn("explore", supervisor)
        self.assertIn("Never launch explore", text)
        self.assertIn("Never launch `explore`", supervisor)
        self.assertNotIn("Never launch generalPurpose", text)
        self.assertNotIn("Never launch `generalPurpose`", supervisor)
        self.assertNotIn("Never use the Task tool", supervisor)
        self.assertNotIn("Never use Task", text)
        self.assertNotIn("Do not substitute Task", text)
        self.assertNotIn("Do not substitute Task", supervisor)
        self.assertIn("/agent", text)
        self.assertIn("/agent", supervisor)
        self.assertIn("tests only, leave red, pytest/gtest", supervisor)
        self.assertIn("do not edit tests", supervisor)
        self.assertIn("stubs only, no behavior", supervisor)
        self.assertIn("remove only the named duplication", supervisor)
        self.assertIn("The Task prompt MUST start with that worker's constraints", text)
        self.assertIn("The Task prompt MUST start with that worker's constraints", supervisor)

    def test_empty_vm_start_prompt_names_agent_root(self) -> None:
        text = start_prompt("/tmp/money")
        self.assertIn("root /agent", text)
        self.assertNotIn("write only in the clone root", text)

    def test_repo_start_prompt_names_clone_root(self) -> None:
        text = start_prompt(
            "/tmp/money",
            repo_url="https://github.com/kent/money",
            starting_ref="main",
        )
        self.assertIn("write only in the clone root", text)


if __name__ == "__main__":
    unittest.main()
