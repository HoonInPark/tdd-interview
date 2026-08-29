from importlib import resources


def load(name: str) -> str:
    return resources.files(__package__).joinpath(name).read_text(encoding="utf-8")


SUPERVISOR = load("supervisor.md")
BRIEF = load("brief.md")
TEST = load("test.md")
GREEN = load("green.md")
REFACTOR = load("refactor.md")
