from dataclasses import dataclass

from neuroctivity.domain.review import normalize_author_name, validated_name, validated_text


@dataclass(frozen=True, slots=True)
class Question:
    text: str
    name: str | None


def optional_name(raw: str | None) -> str | None:
    if raw is None or not normalize_author_name(raw):
        return None
    return validated_name(raw)


def new_question(text: str, name: str | None) -> Question:
    return Question(text=validated_text(text), name=optional_name(name))
