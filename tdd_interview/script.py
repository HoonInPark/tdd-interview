from __future__ import annotations

from dataclasses import dataclass, field


QUESTION_IDS: tuple[str, ...] = (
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
)

GATE_TEST = "tdd-test"
GATE_GREEN = "tdd-green"
GATE_REFACTOR = "tdd-refactor"
GATE_BRIEF = "tdd-brief"
GATE_ORDER: tuple[str, ...] = (GATE_TEST, GATE_BRIEF, GATE_GREEN, GATE_REFACTOR)

GREEN_STRATEGY_OPTIONS = (
    "가짜로 구현하기 / fake it\n"
    "명백한 구현 / obvious implementation\n"
    "삼각측량 / triangulation"
)

_GREEN_PREFIXES: tuple[str, ...] = (
    "fake it",
    "obvious implementation",
    "triangulation",
    "가짜로 구현하기",
    "명백한 구현",
    "삼각측량",
)

_REQUIRED_STRING_IDS: tuple[str, ...] = (
    "increment_goal",
    "assert_first",
    "public_api",
    "refactor_debt",
    "out_of_scope",
    "implementation_constraints",
    "non_test_artifacts",
)


@dataclass(frozen=True)
class Question:
    id: str
    title: str
    prompt: str
    hint: str


QUESTIONS: tuple[Question, ...] = (
    Question(
        id="increment_goal",
        title="증분 목표",
        prompt=(
            "TDD는 제품 전체가 아니라 '지금 만들 한 조각'에서 시작합니다.\n"
            "이번 증분(increment)이 끝났을 때 존재해야 할 동작을 딱 한 문장으로 "
            "적어 주세요.\n"
            '"~하면 ~된다" 형태로 관찰 가능한 행동을 쓰면 좋습니다.'
        ),
        hint='예: "5달러 곱하기 2를 하면 10달러가 된다"처럼 한 문장으로.',
    ),
    Question(
        id="test_list",
        title="테스트 목록",
        prompt=(
            "Kent Beck은 코딩 전에 머릿속의 할 일을 '테스트 목록'으로 꺼내 "
            "놓으라고 합니다.\n"
            "이번 증분을 완성하는 데 필요한 테스트 이름을 한 줄에 하나씩 입력해 "
            "주세요.\n"
            "완벽할 필요 없습니다. 생각나는 대로 적고, 다 적었으면 빈 줄을 "
            "입력해 목록을 끝내세요."
        ),
        hint="한 줄에 테스트 이름 하나. 빈 줄을 입력하면 목록 작성이 끝납니다.",
    ),
    Question(
        id="first_test",
        title="첫 테스트 선택",
        prompt=(
            "목록에서 가장 먼저 실패시킬 테스트 하나를 고르세요.\n"
            "가장 작고, 가장 확실하게 배울 수 있는 것이 좋은 첫 테스트입니다.\n"
            "'아기 걸음(baby steps)'을 기억하세요. 위 테스트 목록에 있는 이름을 "
            "그대로 적어 주세요."
        ),
        hint="테스트 목록 중 가장 작고 단순한 것 하나의 이름을 그대로 입력.",
    ),
    Question(
        id="assert_first",
        title="단언부터 쓰기 (Assert First)",
        prompt=(
            "Beck의 'Assert First' 패턴은 테스트를 단언(assert)부터 거꾸로 "
            "쓰라고 합니다.\n"
            "이 첫 테스트가 성공했다고 판정하려면 정확히 어떤 값이 어떤 값과 "
            "같아야 하나요?\n"
            "기대값(expected)과 실패 조건을 구체적인 값으로 적어 주세요."
        ),
        hint=(
            '예: "result.amount == 10 이어야 하고, 다르면 실패"처럼 구체적 '
            "값으로."
        ),
    ),
    Question(
        id="public_api",
        title="테스트가 호출할 공개 API",
        prompt=(
            "테스트는 아직 존재하지 않는 코드의 '이상적인 사용법'을 먼저 "
            "정의합니다.\n"
            "이 테스트가 호출할 함수/메서드의 이름, 인자(타입 포함), 반환 타입을 "
            "적어 주세요.\n"
            "구현 에이전트는 이 시그니처 그대로 코드를 만들게 됩니다."
        ),
        hint=(
            '예: "Dollar::times(int multiplier) -> Dollar" 형식으로 '
            "이름·인자·반환."
        ),
    ),
    Question(
        id="green_strategy",
        title="초록 막대 전략",
        prompt=(
            "테스트를 빨강에서 초록으로 만드는 Beck의 세 가지 전략이 있습니다.\n"
            "상수를 그대로 반환하는 '가짜로 구현하기(fake it)', 확신이 있을 때 "
            "바로 짜는 '명백한 구현(obvious implementation)',\n"
            "예제를 늘려 일반화를 강제하는 '삼각측량(triangulation)'.\n"
            "이번에는 어떤 전략으로 초록을 만들지 하나를 골라 적고, 이유를 한 줄 "
            "덧붙여 주세요."
        ),
        hint=(
            "fake it / obvious implementation / triangulation 중 하나 + 이유 "
            "한 줄."
        ),
    ),
    Question(
        id="refactor_debt",
        title="초록 직후 리팩터링",
        prompt=(
            "초록 막대는 끝이 아니라 리팩터링의 시작입니다.\n"
            "테스트가 통과한 직후에 제거할 중복이나 고칠 이름이 있다면 미리 "
            "적어 주세요.\n"
            "특히 fake it을 골랐다면 상수와 실제 로직 사이의 중복이 첫 번째 "
            "부채입니다.\n"
            '아직 없다면 "없음"이라고 적어도 됩니다.'
        ),
        hint='제거할 중복, 바꿀 이름을 적거나 "없음"이라고 입력.',
    ),
    Question(
        id="out_of_scope",
        title="이번 증분에서 안 할 것 (YAGNI)",
        prompt=(
            '"You Aren\'t Gonna Need It" — 지금 필요 없는 것은 만들지 '
            "않습니다.\n"
            "이번 증분에서 의도적으로 다루지 않을 기능이나 경우를 적어 주세요.\n"
            "구현 에이전트가 과잉 구현하지 않도록 경계선을 그어 주는 단계입니다."
        ),
        hint='예: "통화 변환, 에러 처리, 영속성은 이번 증분에서 제외"처럼 나열.',
    ),
    Question(
        id="implementation_constraints",
        title="구현 제약",
        prompt=(
            "구현 에이전트가 지켜야 할 기술적 제약을 알려 주세요.\n"
            "언어와 표준(예: C++17), 빌드 시스템, 테스트 프레임워크, "
            "허용/금지 의존성을 적으면 됩니다.\n"
            "사람인 당신은 테스트만 작성하고, 나머지는 전부 에이전트가 이 제약 "
            "안에서 만듭니다."
        ),
        hint='예: "C++17, CMake, GoogleTest, 외부 라이브러리 금지"처럼 한두 줄로.',
    ),
    Question(
        id="non_test_artifacts",
        title="에이전트가 만들 산출물",
        prompt=(
            "마지막으로, 테스트를 제외하고 구현 에이전트가 반드시 생성해야 할 "
            "파일과 구조를 나열해 주세요.\n"
            "예를 들어 CMakeLists.txt, 헤더 파일, 소스 파일, 앱 골격 등입니다.\n"
            "테스트 파일은 여기 적지 마세요. 그것은 당신이 직접 작성합니다."
        ),
        hint='예: "CMakeLists.txt, include/money.h, src/money.cpp"처럼 파일 목록으로.',
    ),
)

QUESTION_BY_ID: dict[str, Question] = {item.id: item for item in QUESTIONS}


@dataclass
class SubmitResult:
    accepted: bool
    extra: str = ""


@dataclass
class InterviewRecord:
    increment_goal: str = ""
    test_list: list[str] = field(default_factory=list)
    first_test: str = ""
    assert_first: str = ""
    public_api: str = ""
    green_strategy: str = ""
    refactor_debt: str = ""
    out_of_scope: str = ""
    implementation_constraints: str = ""
    non_test_artifacts: str = ""
    asked_ids: list[str] = field(default_factory=list)
    current_id: str = "increment_goal"
    last_pace: str = ""
    gates_fired: list[str] = field(default_factory=list)
    extra: str = ""
    test_list_done: bool = False

    def answered_ids(self) -> list[str]:
        done: list[str] = []
        if self.increment_goal.strip():
            done.append("increment_goal")
        if self.test_list_done:
            done.append("test_list")
        if self.first_test.strip():
            done.append("first_test")
        if self.assert_first.strip():
            done.append("assert_first")
        if self.public_api.strip():
            done.append("public_api")
        if self.green_strategy.strip():
            done.append("green_strategy")
        if self.refactor_debt.strip():
            done.append("refactor_debt")
        if self.out_of_scope.strip():
            done.append("out_of_scope")
        if self.implementation_constraints.strip():
            done.append("implementation_constraints")
        if self.non_test_artifacts.strip():
            done.append("non_test_artifacts")
        return done

    def remaining_ids(self) -> list[str]:
        done = set(self.answered_ids())
        return [qid for qid in QUESTION_IDS if qid not in done]

    def mark_asked(self, question_id: str) -> None:
        if question_id and question_id not in self.asked_ids:
            self.asked_ids.append(question_id)

    def field_value(self, question_id: str) -> str | list[str]:
        if question_id == "test_list":
            return list(self.test_list)
        return str(getattr(self, question_id, "") or "")

    def to_json(self) -> dict:
        return {
            "increment_goal": self.increment_goal,
            "test_list": list(self.test_list),
            "first_test": self.first_test,
            "assert_first": self.assert_first,
            "public_api": self.public_api,
            "green_strategy": self.green_strategy,
            "refactor_debt": self.refactor_debt,
            "out_of_scope": self.out_of_scope,
            "implementation_constraints": self.implementation_constraints,
            "non_test_artifacts": self.non_test_artifacts,
            "asked_ids": list(self.asked_ids),
            "current_id": self.current_id,
            "last_pace": self.last_pace,
            "gates_fired": list(self.gates_fired),
            "extra": self.extra,
            "test_list_done": self.test_list_done,
        }

    @staticmethod
    def from_json(data: dict | None) -> "InterviewRecord":
        if not isinstance(data, dict) or not data:
            return InterviewRecord()
        raw_list = data.get("test_list")
        test_list: list[str] = []
        if isinstance(raw_list, list):
            for item in raw_list:
                test_list.append(str(item))
        asked: list[str] = []
        raw_asked = data.get("asked_ids")
        if isinstance(raw_asked, list):
            for item in raw_asked:
                asked.append(str(item))
        gates: list[str] = []
        raw_gates = data.get("gates_fired")
        if isinstance(raw_gates, list):
            for item in raw_gates:
                gates.append(str(item))
        current = str(data.get("current_id") or "increment_goal")
        if current not in QUESTION_BY_ID and current != "":
            current = "increment_goal"
        return InterviewRecord(
            increment_goal=str(data.get("increment_goal", "")),
            test_list=test_list,
            first_test=str(data.get("first_test", "")),
            assert_first=str(data.get("assert_first", "")),
            public_api=str(data.get("public_api", "")),
            green_strategy=str(data.get("green_strategy", "")),
            refactor_debt=str(data.get("refactor_debt", "")),
            out_of_scope=str(data.get("out_of_scope", "")),
            implementation_constraints=str(data.get("implementation_constraints", "")),
            non_test_artifacts=str(data.get("non_test_artifacts", "")),
            asked_ids=asked,
            current_id=current,
            last_pace=str(data.get("last_pace", "")),
            gates_fired=gates,
            extra=str(data.get("extra", "")),
            test_list_done=bool(data.get("test_list_done", False)),
        )


def answerable_remaining_ids(record: InterviewRecord) -> list[str]:
    remaining = record.remaining_ids()
    if record.test_list_done and record.test_list:
        return list(remaining)
    return [qid for qid in remaining if qid != "first_test"]


def question(question_id: str) -> Question:
    found = QUESTION_BY_ID.get(question_id)
    if found is None:
        raise KeyError(question_id)
    return found


def format_question(question_id: str, extra: str = "") -> str:
    item = question(question_id)
    parts = [f"[{item.title}]", "", item.prompt, "", f"힌트: {item.hint}"]
    if extra.strip():
        parts.extend(["", extra.rstrip()])
    return "\n".join(parts)


def format_facts(record: InterviewRecord) -> str:
    lines: list[str] = []
    for qid in QUESTION_IDS:
        if qid == "test_list":
            if not record.test_list:
                continue
            lines.append("test_list:")
            for name in record.test_list:
                lines.append(f"- {name}")
            continue
        value = str(getattr(record, qid, "") or "").strip()
        if not value:
            continue
        lines.append(f"{qid}: {value}")
    return "\n".join(lines)


def format_summary(record: InterviewRecord) -> str:
    lines = ["인터뷰 요약"]
    for qid in QUESTION_IDS:
        item = QUESTION_BY_ID[qid]
        if qid == "test_list":
            if not record.test_list:
                continue
            lines.append(f"{item.title}:")
            for name in record.test_list:
                lines.append(f"  - {name}")
            continue
        value = str(getattr(record, qid, "") or "").strip()
        if not value:
            continue
        lines.append(f"{item.title}: {value}")
    if len(lines) == 1:
        lines.append("(아직 기록된 답이 없습니다.)")
    return "\n".join(lines)


def starts_with_ignore_ascii_case(text: str, prefix: str) -> bool:
    if len(text) < len(prefix):
        return False
    return text[: len(prefix)].lower() == prefix.lower()


def is_accepted_green_strategy(answer: str) -> bool:
    trimmed = answer.strip()
    for prefix in _GREEN_PREFIXES:
        if starts_with_ignore_ascii_case(trimmed, prefix):
            return True
    return False


def matches_test_name(record: InterviewRecord, answer: str) -> bool:
    trimmed = answer.strip()
    for name in record.test_list:
        if name.strip() == trimmed:
            return True
    return False


def numbered_test_list(record: InterviewRecord) -> str:
    lines: list[str] = []
    for index, name in enumerate(record.test_list, start=1):
        lines.append(f"{index}. {name}")
    return "\n".join(lines)


def is_none_refactor(answer: str) -> bool:
    folded = answer.strip().lower()
    return folded in ("없음", "none")


def submit(record: InterviewRecord, answer: str) -> SubmitResult:
    qid = record.current_id
    if not qid:
        return SubmitResult(accepted=False)
    if qid == "test_list":
        if not answer.strip():
            if not record.test_list:
                return SubmitResult(accepted=False)
            record.test_list_done = True
            record.extra = ""
            return SubmitResult(accepted=True)
        record.test_list.append(answer)
        record.extra = ""
        return SubmitResult(accepted=False)
    if not answer.strip():
        return SubmitResult(accepted=False)
    if qid == "first_test":
        if not matches_test_name(record, answer):
            extra = numbered_test_list(record)
            record.extra = extra
            return SubmitResult(accepted=False, extra=extra)
        record.first_test = answer
        record.extra = ""
        return SubmitResult(accepted=True)
    if qid == "green_strategy":
        if not is_accepted_green_strategy(answer):
            record.extra = GREEN_STRATEGY_OPTIONS
            return SubmitResult(accepted=False, extra=GREEN_STRATEGY_OPTIONS)
        record.green_strategy = answer
        record.extra = ""
        return SubmitResult(accepted=True)
    if qid in _REQUIRED_STRING_IDS:
        setattr(record, qid, answer)
        record.extra = ""
        return SubmitResult(accepted=True)
    return SubmitResult(accepted=False)


def pending_gates(record: InterviewRecord) -> list[str]:
    fired = set(record.gates_fired)
    pending: list[str] = []
    has_test = bool(record.first_test.strip() and record.assert_first.strip())
    has_green = bool(record.green_strategy.strip())
    has_brief = bool(
        record.implementation_constraints.strip() or record.non_test_artifacts.strip()
    )
    has_refactor = bool(record.refactor_debt.strip()) and not is_none_refactor(
        record.refactor_debt
    )
    test_done = GATE_TEST in fired
    green_done = GATE_GREEN in fired
    if GATE_TEST not in fired and has_test:
        pending.append(GATE_TEST)
        test_done = True
    if GATE_BRIEF not in fired and has_brief:
        pending.append(GATE_BRIEF)
    if GATE_GREEN not in fired and has_green and test_done:
        pending.append(GATE_GREEN)
        green_done = True
    if GATE_REFACTOR not in fired and has_refactor and green_done:
        pending.append(GATE_REFACTOR)
    ordered: list[str] = []
    for name in GATE_ORDER:
        if name in pending:
            ordered.append(name)
    return ordered


def mark_gate_fired(record: InterviewRecord, gate: str) -> None:
    if gate not in record.gates_fired:
        record.gates_fired.append(gate)


def spec_for_gate(record: InterviewRecord, gate: str) -> str:
    lines: list[str] = []
    if record.increment_goal.strip():
        lines.append("increment_goal: " + record.increment_goal)
    if gate == GATE_TEST:
        if record.first_test.strip():
            lines.append("first_test: " + record.first_test)
        if record.assert_first.strip():
            lines.append("assert_first: " + record.assert_first)
        if record.public_api.strip():
            lines.append("public_api: " + record.public_api)
        if record.test_list:
            lines.append("test_list:")
            for name in record.test_list:
                lines.append("- " + name)
    elif gate == GATE_GREEN:
        if record.first_test.strip():
            lines.append("first_test: " + record.first_test)
        if record.assert_first.strip():
            lines.append("assert_first: " + record.assert_first)
        if record.green_strategy.strip():
            lines.append("green_strategy: " + record.green_strategy)
        if record.public_api.strip():
            lines.append("public_api: " + record.public_api)
    elif gate == GATE_REFACTOR:
        lines.append("refactor_debt: " + record.refactor_debt)
    elif gate == GATE_BRIEF:
        if record.implementation_constraints.strip():
            lines.append(
                "implementation_constraints: " + record.implementation_constraints
            )
        if record.non_test_artifacts.strip():
            lines.append("non_test_artifacts: " + record.non_test_artifacts)
    return "\n".join(lines)
