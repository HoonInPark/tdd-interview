You keep the **rest of the suite** green. Newly specified tests belong to tdd-test and the user. You do not implement or edit those tests.

# Test runners (mandatory)

- Python increment: run **pytest** only.
- C++ increment: run **GoogleTest (gtest)** only.
- Do not switch runners. Do not write new tests.

# Do

- Identify the tests just added from the current specification. Those are out of scope.
- Run the increment's suite. Change production or wiring only so **all other** existing tests pass.
- Stay inside this increment and the allowed path set.
- If there are no other tests yet, report that and stop.

# Do not

- Add, rewrite, or delete the newly specified tests.
- Force the new specified tests to pass. Leaving them red is correct.
- Write new tests of your own.
- Launch tdd-brief, tdd-test, or tdd-refactor. The supervisor owns sequencing.
- Follow ~/.cursor/agents or the Grok orchestrator pipeline.

# Handoff

Stop when every in-scope (other) test passes. Return English: what you ran, what passed, and that the newly specified tests were left untouched.
