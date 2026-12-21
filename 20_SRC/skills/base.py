from dataclasses import dataclass, field


@dataclass
class SkillInput:
    raw_text: str
    tokens: list[str]
    context: dict = field(default_factory=dict)


@dataclass
class SkillResult:
    success: bool
    response: str
    data: dict | None = None


class BaseSkill:
    name: str = ""
    description: str = ""

    def can_handle(self, inp: SkillInput) -> bool:
        raise NotImplementedError

    def handle(self, inp: SkillInput) -> SkillResult:
        raise NotImplementedError
