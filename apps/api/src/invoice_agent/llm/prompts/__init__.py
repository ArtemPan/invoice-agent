from functools import cache
from importlib.resources import files
from string import Template

PROMPT_VERSION = "v3"


@cache
def load_prompt(name: str) -> str:
    return files(__package__).joinpath(f"{name}_{PROMPT_VERSION}.md").read_text(encoding="utf-8")


def repair_prompt(previous_json: str, issues: list[str]) -> str:
    template = Template(load_prompt("repair"))
    return template.substitute(previous=previous_json, issues="\n".join(f"- {issue}" for issue in issues))


CHAT_PROMPT_VERSION = "v2"


def chat_prompt(today: str) -> str:
    text = files(__package__).joinpath(f"chat_{CHAT_PROMPT_VERSION}.md").read_text(encoding="utf-8")
    return Template(text).substitute(today=today)
