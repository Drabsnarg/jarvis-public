import string

from skills import SKILLS
from skills.base import SkillInput, SkillResult

_PUNCT = string.punctuation


def route(raw_text: str) -> SkillResult:
    inp = SkillInput(
        raw_text=raw_text,
        tokens=[s for t in raw_text.lower().split() if (s := t.strip(_PUNCT))],
    )
    for skill in SKILLS:
        if skill.can_handle(inp):
            return skill.handle(inp)
    return SkillResult(success=False, response="I don't know how to do that yet.")
