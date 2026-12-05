from __future__ import annotations

import unittest

from tdd_interview.picker import Pick, pick_next_question
from tdd_interview.script import InterviewRecord


class PickerParseTest(unittest.TestCase):
    def test_injected_prompt_fn_parses_json(self) -> None:
        remaining = ["test_list", "first_test", "assert_first"]
        record = InterviewRecord(
            increment_goal="5달러 곱하기 2를 하면 10달러가 된다",
            current_id="increment_goal",
        )
        called: list[str] = []

        def prompt_fn(message: str) -> str:
            called.append(message)
            return '{"pace":"fast","next_id":"first_test"}'

        picked = pick_next_question(record, remaining, "key", prompt_fn=prompt_fn)
        self.assertEqual(picked, Pick(pace="fast", next_id="first_test"))
        self.assertEqual(len(called), 1)
        self.assertIn("test_list", called[0])
        self.assertIn("increment_goal", called[0])

    def test_tolerates_fenced_json(self) -> None:
        remaining = ["public_api", "green_strategy"]
        record = InterviewRecord()

        def prompt_fn(_message: str) -> str:
            return (
                "here\n"
                "```json\n"
                '{"pace":"slow","next_id":"public_api"}\n'
                "```\n"
            )

        picked = pick_next_question(record, remaining, "key", prompt_fn=prompt_fn)
        self.assertEqual(picked, Pick(pace="slow", next_id="public_api"))

    def test_unknown_id_falls_back_sequential_slow(self) -> None:
        remaining = ["test_list", "green_strategy"]
        record = InterviewRecord()

        def prompt_fn(_message: str) -> str:
            return '{"pace":"fast","next_id":"invented"}'

        picked = pick_next_question(record, remaining, "key", prompt_fn=prompt_fn)
        self.assertEqual(picked, Pick(pace="slow", next_id="test_list"))

    def test_prompt_fn_error_falls_back(self) -> None:
        remaining = ["assert_first", "public_api"]
        record = InterviewRecord()

        def prompt_fn(_message: str) -> str:
            raise RuntimeError("no network")

        picked = pick_next_question(record, remaining, "key", prompt_fn=prompt_fn)
        self.assertEqual(picked, Pick(pace="slow", next_id="assert_first"))

    def test_garbage_text_falls_back(self) -> None:
        remaining = ["refactor_debt"]
        record = InterviewRecord()

        def prompt_fn(_message: str) -> str:
            return "I think we should ask about tests next."

        picked = pick_next_question(record, remaining, "key", prompt_fn=prompt_fn)
        self.assertEqual(picked, Pick(pace="slow", next_id="refactor_debt"))


if __name__ == "__main__":
    unittest.main()
