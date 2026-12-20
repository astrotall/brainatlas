from collections.abc import Mapping
from datetime import UTC
from uuid import UUID

from neuroctivity.application.ports import Notice, Verdict
from neuroctivity.domain.question import Question
from neuroctivity.domain.review import (
    MAX_RATING,
    MAX_TEXT_LENGTH,
    MIN_TRANSLATION_LENGTH,
    Language,
    ReviewStatus,
    StoredReview,
    other_language,
)

SHORT_ID_LENGTH = 8
FILLED_STAR = "★"
EMPTY_STAR = "☆"
TIME_FORMAT = "%d.%m.%Y %H:%M UTC"
APPROVE_LABEL = "✅ Одобрить"
REJECT_LABEL = "❌ Отклонить"
NO_NAME = "не указано"
NAME_LABEL = "Имя:"
NAME_PREFIX = "│ "
CONTACT_LABEL = "Контакт:"
QUESTION_HEADER = "Вопрос психологу"
ANONYMOUS_NAME = "Аноним"

LANGUAGE_NAMES: Mapping[Language, str] = {Language.RU: "русский", Language.EN: "английский"}

NOTICES: Mapping[Notice, str] = {
    Notice.SEND_TRANSLATION: "Пришлите перевод ответом на сообщение с запросом.",
    Notice.APPROVED: "✅ Отзыв одобрен, перевод сохранён.",
    Notice.REJECTED: "Отзыв отклонён.",
    Notice.ALREADY_APPROVED: "Отзыв уже одобрен — ничего не изменено.",
    Notice.ALREADY_REJECTED: "Отзыв уже отклонён — ничего не изменено.",
    Notice.NOT_FOUND: "Отзыв не найден.",
    Notice.UNKNOWN_ACTION: "Неизвестное действие.",
    Notice.NOT_TEXT: "Пришлите перевод обычным текстом.",
    Notice.TOO_SHORT: (
        f"Перевод слишком короткий: нужно не меньше {MIN_TRANSLATION_LENGTH} символов. "
        "Ответьте на запрос ещё раз."
    ),
    Notice.TOO_LONG: (
        f"Перевод слишком длинный: не больше {MAX_TEXT_LENGTH} символов. Ответьте на запрос ещё раз."
    ),
    Notice.LINKS_NOT_ALLOWED: "Перевод содержит ссылку. Уберите её и ответьте на запрос ещё раз.",
    Notice.SAME_AS_ORIGINAL: (
        "Перевод совпадает с оригиналом. Пришлите текст на другом языке ответом на запрос ещё раз."
    ),
    Notice.NOT_A_PROMPT: "Это не запрос перевода, или он устарел. Нажмите «Одобрить» ещё раз.",
    Notice.NOT_A_REPLY: (
        "Чтобы сохранить перевод, ответьте на сообщение с запросом. /pending — показать отзывы на модерации."
    ),
    Notice.HELP: (
        "Модерация отзывов Neuroctivity.\n\n"
        "«Одобрить» — бот попросит перевод; ответьте на его сообщение текстом перевода, "
        "и отзыв будет опубликован на обоих языках.\n"
        "«Отклонить» — отзыв не будет опубликован, его текст удаляется.\n"
        "Если после отказа в чате остались копии карточки, нажмите любую кнопку на каждой — текст сотрётся.\n"
        "Имя автора публикуется как есть, без перевода.\n"
        "/pending — заново показать отзывы, ожидающие модерации."
    ),
    Notice.TEMPORARY_ERROR: "Временная ошибка. Попробуйте ещё раз через минуту.",
}


def short_id(review_id: UUID) -> str:
    return str(review_id)[:SHORT_ID_LENGTH]


def name_lines(name: str | None) -> str:
    return f"{NAME_LABEL}\n{NAME_PREFIX}{name}" if name else f"{NAME_LABEL} {NO_NAME}"


def card_text(review: StoredReview) -> str:
    stars = FILLED_STAR * review.rating + EMPTY_STAR * (MAX_RATING - review.rating)
    received = review.created_at.astimezone(UTC).strftime(TIME_FORMAT)
    header = (
        f"Отзыв на модерации · {short_id(review.id)}\n"
        f"Оценка: {stars} ({review.rating}/{MAX_RATING})\n"
        f"{name_lines(review.name)}\n"
        f"Язык: {LANGUAGE_NAMES[review.lang]}\n"
        f"Получен: {received}"
    )
    return f"{header}\n\n{review.text}"


def contact_lines(contact: str | None) -> str:
    return f"\n{CONTACT_LABEL}\n{NAME_PREFIX}{contact}" if contact else ""


def question_text(question: Question) -> str:
    header = (
        f"{QUESTION_HEADER}\n{name_lines(question.name or ANONYMOUS_NAME)}{contact_lines(question.contact)}"
    )
    return f"{header}\n\n{question.text}"


def awaiting_text(review: StoredReview) -> str:
    target = LANGUAGE_NAMES[other_language(review.lang)]
    return f"{card_text(review)}\n\n⏳ Ждём перевод на {target}: ответьте на сообщение с запросом."


def prompt_text(review: StoredReview) -> str:
    target = LANGUAGE_NAMES[other_language(review.lang)]
    return f"Пришлите перевод отзыва {short_id(review.id)} на {target} язык ответом на это сообщение."


def prompt_placeholder(review: StoredReview) -> str:
    return f"Перевод на {LANGUAGE_NAMES[other_language(review.lang)]}"


def verdict_text(verdict: Verdict) -> str:
    label = short_id(verdict.review_id)
    if verdict.status is ReviewStatus.APPROVED and verdict.review is not None:
        return f"{card_text(verdict.review)}\n\n✅ Одобрен, перевод сохранён."
    if verdict.status is ReviewStatus.APPROVED:
        return f"✅ Отзыв {label} одобрен."
    if verdict.status is ReviewStatus.REJECTED:
        return f"❌ Отзыв {label} отклонён. Текст удалён."
    return f"Отзыв {label} не найден."


def pending_report(shown: int, total: int) -> str:
    if total == 0:
        return "Отзывов на модерации нет."
    return f"Отзывов на модерации: {total}. Показано: {shown}."
