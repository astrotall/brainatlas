import asyncio
import logging
from dataclasses import replace
from uuid import UUID

import pytest

from neuroctivity.application.errors import Dependency, DependencyUnavailableError
from neuroctivity.application.moderation import (
    Command,
    Decision,
    Message,
    ModerationUpdate,
    Sender,
    Tap,
    decision_token,
    parse_command,
    parse_decision_token,
)
from neuroctivity.application.ports import MessageRef, Notice, PendingReviews, PromptEntry, Verdict
from neuroctivity.domain.review import Language, ReviewStatus, StoredReview
from neuroctivity.infrastructure.memory import MemoryReviewStore
from tests.fakes import CARD, MODERATOR_ID, FakeStopwatch, ModerationHarness, pending_review
from tests.logs import logged_text

REVIEW = pending_review(1)
TRANSLATION = "Review number 1: a translated text."
STRANGER = 777


def approved_translation(harness: ModerationHarness, review_id: UUID = REVIEW.id) -> dict[Language, str]:
    stored = harness.store.reviews[str(review_id)]
    assert stored.status is ReviewStatus.APPROVED
    return dict(stored.translations)


def approve_with(harness: ModerationHarness, text: str | None, review: StoredReview = REVIEW) -> None:
    harness.tap(Decision.APPROVE, review.id)
    harness.reply(text, reply_to=harness.last_prompt())


@pytest.mark.parametrize(
    ("sender", "chat_id"),
    [
        (Sender(user_id=STRANGER, is_bot=False), MODERATOR_ID),
        (Sender(user_id=MODERATOR_ID, is_bot=False), STRANGER),
        (Sender(user_id=MODERATOR_ID, is_bot=True), MODERATOR_ID),
        (Sender(user_id=STRANGER, is_bot=False), STRANGER),
    ],
    ids=["stranger-in-moderator-chat", "moderator-in-another-chat", "bot-with-moderator-id", "stranger"],
)
def test_anyone_outside_the_allowlist_changes_nothing_and_costs_no_storage_call(
    sender: Sender, chat_id: int
) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    card = MessageRef(chat_id=chat_id, message_id=1)

    harness.run(Tap(callback_id="c", card=card, data=decision_token(Decision.REJECT, REVIEW.id)), sender)
    harness.run(Message(ref=card, reply_to=None, text="/pending"), sender)

    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING
    assert harness.updates.claimed == set()
    assert harness.chat.calls == []


def test_the_same_update_delivered_twice_is_handled_once() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    tap = Tap(callback_id="c", card=CARD, data=decision_token(Decision.APPROVE, REVIEW.id))

    harness.run(tap, update_id=10)
    harness.run(tap, update_id=10)

    assert len(harness.chat.named("ask_translation")) == 1
    assert len(harness.prompts.prompts) == 1


@pytest.mark.parametrize(
    "data",
    [
        None,
        "",
        "m:x:00000000-0000-0000-0000-000000000001",
        "m:a:not-a-uuid",
        "m:a:00000000-0000-0000-0000-00000000000G",
        "m:a:00000000-0000-0000-0000-000000000001:extra",
        "m:a:00000000-0000-0000-0000-000000000001\n",
        "M:A:00000000-0000-0000-0000-000000000001",
        "m:a:0000000000000000000000000000000000001",
        "m:a:00000000-0000-0000-0000-0000000000AB",
    ],
)
def test_an_unknown_button_is_answered_and_touches_nothing(data: str | None) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    harness.run(Tap(callback_id="c", card=CARD, data=data))

    assert harness.chat.notices() == [Notice.UNKNOWN_ACTION]
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING
    assert harness.prompts.prompts == {}


def test_a_decision_token_fits_telegram_callback_data_and_reads_back() -> None:
    review_id = UUID("ffffffff-ffff-ffff-ffff-ffffffffffff")
    for decision in Decision:
        token = decision_token(decision, review_id)
        assert len(token.encode()) <= 64
        assert parse_decision_token(token) == (decision, review_id)


def test_approve_asks_for_a_translation_and_keeps_the_review_pending() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    harness.tap(Decision.APPROVE, REVIEW.id)

    assert harness.chat.notices() == [Notice.SEND_TRANSLATION]
    assert harness.chat.named("ask_translation") == [(CARD, REVIEW.id)]
    assert harness.chat.named("show_awaiting") == [(CARD, REVIEW.id)]
    prompt = MessageRef(chat_id=MODERATOR_ID, message_id=harness.last_prompt())
    assert harness.prompts.prompts[prompt].review_id == REVIEW.id
    assert harness.prompts.prompts[prompt].card == CARD
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


@pytest.mark.parametrize(
    ("lang", "target"), [(Language.RU, Language.EN), (Language.EN, Language.RU)], ids=["ru", "en"]
)
def test_the_reply_is_stored_as_the_other_language_and_publishes_the_review(
    lang: Language, target: Language
) -> None:
    harness = ModerationHarness()
    review = pending_review(3, lang=lang)
    harness.add(review)

    approve_with(harness, f"  {TRANSLATION}\r\n", review)

    assert approved_translation(harness, review.id) == {target: TRANSLATION}
    assert harness.chat.named("show_verdict")[-1] == (CARD, Verdict(review.id, ReviewStatus.APPROVED, review))
    assert harness.chat.named("tell")[-1] == (MODERATOR_ID, Notice.APPROVED, 900)


@pytest.mark.parametrize(
    ("text", "notice"),
    [
        ("a", Notice.TOO_SHORT),
        ("  a \u200b ", Notice.TOO_SHORT),
        ("\u200b\u200b", Notice.TOO_SHORT),
        ("\u3164\u3164\u2800", Notice.TOO_SHORT),
        ("\u0301\u0301", Notice.TOO_SHORT),
        ("\u0301a", Notice.TOO_SHORT),
        ("a\ufffe\U000e0fff", Notice.TOO_SHORT),
        ("x" * 1001, Notice.TOO_LONG),
        ("🧠" * 1001, Notice.TOO_LONG),
        ("See example.com for more", Notice.LINKS_NOT_ALLOWED),
        ("write to me@mail.ru please", Notice.LINKS_NOT_ALLOWED),
        ("t.me/somebody is great", Notice.LINKS_NOT_ALLOWED),
    ],
)
def test_a_translation_that_breaks_a_text_rule_is_refused_and_the_prompt_stays_usable(
    text: str, notice: Notice
) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    prompt = harness.last_prompt()

    harness.reply(text, reply_to=prompt)

    assert harness.chat.notices()[-1] is notice
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING

    harness.reply(TRANSLATION, reply_to=prompt)

    assert approved_translation(harness) == {Language.EN: TRANSLATION}


@pytest.mark.parametrize("text", ["ok", "🧠🧠", "x" * 1000, "🧠" * 1000, "Node.js, т.е. 3.5"])
def test_a_translation_at_the_limits_is_accepted(text: str) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    approve_with(harness, text)

    assert approved_translation(harness) == {Language.EN: text}


@pytest.mark.parametrize(
    ("text", "stored"),
    [
        ("x\u0301\u0301\u0301\u0301\u200d\u200d\u0301 ok", "x\u0301\u0301\u0301\u0301 ok"),
        ("e\u200d\u200d\u0301 ok", "\u00e9 ok"),
        ("\u3164ok\u2800", "ok"),
        (" \u0301\u200dok\uffff", "ok"),
    ],
    ids=["mark-cap-after-joiners", "nfc-after-joiners", "blank-lookalikes", "leading-mark-and-noncharacter"],
)
def test_a_translation_is_stored_normalized_in_one_pass(text: str, stored: str) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    approve_with(harness, text)

    assert approved_translation(harness) == {Language.EN: stored}


@pytest.mark.parametrize(
    "text",
    [
        REVIEW.text,
        REVIEW.text.upper(),
        f"  {REVIEW.text}\u200b \n",
        REVIEW.text.replace(" ", "\t"),
    ],
    ids=["exact", "other-case", "invisible-and-whitespace", "tabs-for-spaces"],
)
def test_a_translation_identical_to_the_original_is_refused_and_the_prompt_stays_usable(text: str) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    prompt = harness.last_prompt()

    harness.reply(text, reply_to=prompt)

    assert harness.chat.notices()[-1] is Notice.SAME_AS_ORIGINAL
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING
    assert harness.chat.named("show_verdict") == []

    harness.reply(TRANSLATION, reply_to=prompt)

    assert approved_translation(harness) == {Language.EN: TRANSLATION}


@pytest.mark.parametrize(
    "original",
    ["👍👍👍👍👍👍👍👍👍👍", "10/10 !!! 5+ 👍", "🧠🧠🧠🧠🧠 ★★★★★"],
    ids=["emoji", "digits-and-symbols", "emoji-and-stars"],
)
def test_a_review_without_letters_can_keep_its_text_as_the_translation(original: str) -> None:
    review = replace(REVIEW, text=original)
    harness = ModerationHarness()
    harness.add(review)

    approve_with(harness, original, review)

    assert approved_translation(harness) == {Language.EN: original}


@pytest.mark.parametrize(
    "text",
    [REVIEW.text[:-1], f"{REVIEW.text}!", f"{REVIEW.text} (translated)"],
    ids=["one-character-shorter", "one-character-longer", "with-more"],
)
def test_a_translation_that_differs_from_the_original_by_anything_is_accepted(text: str) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    approve_with(harness, text)

    assert approved_translation(harness) == {Language.EN: text}


class ExplodingStore(MemoryReviewStore):
    async def reject(self, review_id: UUID) -> ReviewStatus | None:
        del review_id
        message = "killed mid-update"
        raise RuntimeError(message)


def test_an_update_that_failed_unexpectedly_is_not_processed_again_on_telegrams_retry(
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = ModerationHarness(store_port=ExplodingStore())
    harness.add(REVIEW)
    tap = Tap(callback_id="c", card=CARD, data=decision_token(Decision.REJECT, REVIEW.id))

    with pytest.raises(RuntimeError):
        harness.run(tap, update_id=41)
    harness.store_port = None
    with caplog.at_level(logging.INFO):
        harness.run(tap, update_id=41)

    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING
    assert harness.chat.calls == []
    assert [vars(record).get("reason") for record in caplog.records] == ["duplicate"]


def test_a_reply_without_text_asks_for_text_and_keeps_the_prompt() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)

    harness.reply(None, reply_to=harness.last_prompt())

    assert harness.chat.notices()[-1] is Notice.NOT_TEXT
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


def test_a_second_reply_never_overwrites_the_first_translation() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    prompt = harness.last_prompt()

    harness.reply(TRANSLATION, reply_to=prompt)
    harness.reply("A different translation.", reply_to=prompt)

    assert approved_translation(harness) == {Language.EN: TRANSLATION}
    assert harness.chat.notices()[-1] is Notice.ALREADY_APPROVED


def test_two_prompts_for_one_review_publish_it_once() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    first = harness.last_prompt()
    harness.tap(Decision.APPROVE, REVIEW.id)
    second = harness.last_prompt()

    harness.reply(TRANSLATION, reply_to=second)
    harness.reply("Late translation.", reply_to=first)

    assert first != second
    assert approved_translation(harness) == {Language.EN: TRANSLATION}
    assert harness.chat.notices()[-1] is Notice.ALREADY_APPROVED


def test_a_translation_after_a_rejection_is_not_stored() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    prompt = harness.last_prompt()
    harness.tap(Decision.REJECT, REVIEW.id)

    harness.reply(TRANSLATION, reply_to=prompt)

    assert str(REVIEW.id) not in harness.store.reviews
    assert harness.chat.notices()[-1] is Notice.ALREADY_REJECTED


def test_a_reply_whose_review_vanished_says_not_found() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    del harness.store.reviews[str(REVIEW.id)]

    harness.reply(TRANSLATION, reply_to=harness.last_prompt())

    assert harness.chat.notices()[-1] is Notice.NOT_FOUND


def test_reject_removes_the_review_and_its_text_for_good() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    harness.tap(Decision.REJECT, REVIEW.id)

    assert asyncio.run(harness.store.lookup(REVIEW.id)) is ReviewStatus.REJECTED
    assert asyncio.run(harness.store.list_pending(10)).total == 0
    assert asyncio.run(harness.store.list_approved(10)).reviews == []
    assert harness.chat.notices() == [Notice.REJECTED]
    assert harness.chat.named("show_verdict") == [(CARD, Verdict(REVIEW.id, ReviewStatus.REJECTED))]


@pytest.mark.parametrize(
    ("first", "second", "notice", "status"),
    [
        (Decision.REJECT, Decision.REJECT, Notice.ALREADY_REJECTED, ReviewStatus.REJECTED),
        (Decision.REJECT, Decision.APPROVE, Notice.ALREADY_REJECTED, ReviewStatus.REJECTED),
    ],
)
def test_a_decided_review_refuses_every_further_tap(
    first: Decision, second: Decision, notice: Notice, status: ReviewStatus
) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(first, REVIEW.id)
    calls = len(harness.chat.calls)

    harness.tap(second, REVIEW.id)

    assert harness.chat.notices()[-1] is notice
    assert harness.chat.calls[calls:][-1] == ("show_verdict", (CARD, Verdict(REVIEW.id, status)))
    assert harness.chat.named("ask_translation") == []


@pytest.mark.parametrize("decision", list(Decision))
def test_an_approved_review_refuses_every_further_tap(decision: Decision) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    approve_with(harness, TRANSLATION)
    prompts = len(harness.chat.named("ask_translation"))

    harness.tap(decision, REVIEW.id)

    assert harness.chat.notices()[-1] is Notice.ALREADY_APPROVED
    assert approved_translation(harness) == {Language.EN: TRANSLATION}
    assert len(harness.chat.named("ask_translation")) == prompts
    assert harness.chat.named("show_verdict")[-1] == (CARD, Verdict(REVIEW.id, ReviewStatus.APPROVED))


@pytest.mark.parametrize("decision", list(Decision))
def test_a_tap_on_an_unknown_review_says_not_found_and_clears_the_buttons(decision: Decision) -> None:
    harness = ModerationHarness()

    harness.tap(decision, REVIEW.id)

    assert harness.chat.notices() == [Notice.NOT_FOUND]
    assert harness.chat.named("show_verdict") == [(CARD, Verdict(REVIEW.id, None))]


@pytest.mark.parametrize(
    ("text", "reply_to", "notice"),
    [
        ("Some translation text", None, Notice.NOT_A_REPLY),
        ("Some translation text", 12345, Notice.NOT_A_PROMPT),
        (None, None, Notice.NOT_A_REPLY),
        (None, 12345, Notice.NOT_A_PROMPT),
        ("/start", None, Notice.HELP),
        ("/help", None, Notice.HELP),
        ("/unknown", None, Notice.HELP),
        ("/", None, Notice.HELP),
    ],
)
def test_a_message_that_is_not_a_prompt_reply_gets_a_hint(
    text: str | None, reply_to: int | None, notice: Notice
) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    harness.reply(text, reply_to=reply_to)

    assert harness.chat.named("tell") == [(MODERATOR_ID, notice, 900)]
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


@pytest.mark.parametrize(
    ("text", "command"),
    [
        ("/pending", Command.PENDING),
        ("/pending@NeuroctivityBot", Command.PENDING),
        ("/PENDING", Command.PENDING),
        ("/pending now please", Command.PENDING),
        ("/start", Command.START),
        ("/pendingx", Command.HELP),
        ("pending", None),
        (" /pending", None),
        ("", None),
        (None, None),
    ],
)
def test_parses_commands_with_an_optional_bot_name(text: str | None, command: Command | None) -> None:
    assert parse_command(text) is command


def test_a_command_sent_as_a_reply_to_a_prompt_is_taken_as_the_translation() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    approve_with(harness, "/pending")

    assert approved_translation(harness) == {Language.EN: "/pending"}
    assert harness.chat.named("report_pending") == []


def test_a_command_replying_to_some_other_message_still_runs() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)

    harness.reply("/pending", reply_to=12345)

    assert harness.chat.named("report_pending") == [(MODERATOR_ID, 1, 1)]


def test_pending_resends_the_oldest_reviews_up_to_the_limit_and_reports_the_total() -> None:
    harness = ModerationHarness(pending_limit=10)
    reviews = [pending_review(number, minutes=30 - number) for number in range(1, 13)]
    harness.add(*reviews, pending_review(98, minutes=-6), pending_review(99, minutes=-5))
    harness.tap(Decision.REJECT, UUID(int=98))
    approve_with(harness, TRANSLATION, pending_review(99, minutes=-5))

    harness.reply("/pending", reply_to=None)

    oldest_first = [review.id for review in sorted(reviews, key=lambda review: review.created_at)][:10]
    assert harness.chat.named("send_card") == oldest_first
    assert harness.chat.named("report_pending") == [(MODERATOR_ID, 10, 12)]


def test_pending_with_nothing_waiting_reports_zero() -> None:
    harness = ModerationHarness()

    harness.reply("/pending", reply_to=None)

    assert harness.chat.named("send_card") == []
    assert harness.chat.named("report_pending") == [(MODERATOR_ID, 0, 0)]


@pytest.mark.parametrize(("step", "shown"), [(2.4, 3), (2.5, 2), (5.0, 1), (6.0, 1)])
def test_pending_stops_sending_when_the_time_budget_runs_out(step: float, shown: int) -> None:
    harness = ModerationHarness(stopwatch=FakeStopwatch(step=step), budget_seconds=5.0)
    harness.add(*(pending_review(number, minutes=number) for number in range(1, 6)))

    harness.reply("/pending", reply_to=None)

    assert len(harness.chat.named("send_card")) == shown
    assert harness.chat.named("report_pending") == [(MODERATOR_ID, shown, 5)]


class UnavailableStore:
    async def lookup(self, review_id: UUID) -> StoredReview | ReviewStatus | None:
        del review_id
        raise DependencyUnavailableError(Dependency.STORE)

    async def approve(self, review_id: UUID, lang: Language, translation: str) -> ReviewStatus | None:
        del review_id, lang, translation
        raise DependencyUnavailableError(Dependency.STORE)

    async def reject(self, review_id: UUID) -> ReviewStatus | None:
        del review_id
        raise DependencyUnavailableError(Dependency.STORE)

    async def list_pending(self, limit: int) -> PendingReviews:
        del limit
        raise DependencyUnavailableError(Dependency.STORE)


@pytest.mark.parametrize(
    "event",
    [
        Tap(callback_id="c", card=CARD, data=decision_token(Decision.APPROVE, REVIEW.id)),
        Tap(callback_id="c", card=CARD, data=decision_token(Decision.REJECT, REVIEW.id)),
        Message(ref=MessageRef(chat_id=MODERATOR_ID, message_id=9), reply_to=None, text="/pending"),
    ],
)
def test_an_unavailable_store_tells_the_moderator_to_retry(event: Tap | Message) -> None:
    harness = ModerationHarness(store_port=UnavailableStore())

    harness.run(event)

    assert harness.chat.named("tell") == [(MODERATOR_ID, Notice.TEMPORARY_ERROR, None)]
    assert harness.chat.named("ask_translation") == []
    assert harness.chat.named("show_verdict") == []


def answers_and_messages(harness: ModerationHarness) -> list[tuple[str, object]]:
    return [call for call in harness.chat.calls if call[0] in {"answer", "tell"}]


RETRY_TAP = [
    ("answer", ("callback", Notice.TEMPORARY_ERROR)),
    ("tell", (MODERATOR_ID, Notice.TEMPORARY_ERROR, None)),
]


@pytest.mark.parametrize("decision", list(Decision))
def test_a_tap_is_answered_and_the_chat_is_told_when_the_store_fails(decision: Decision) -> None:
    harness = ModerationHarness(store_port=UnavailableStore())

    harness.tap(decision, REVIEW.id)

    assert harness.chat.calls == RETRY_TAP


def test_a_message_is_never_answered_as_a_button_when_the_store_fails() -> None:
    harness = ModerationHarness(store_port=UnavailableStore())

    harness.reply("/pending", reply_to=None)

    assert harness.chat.calls == [("tell", (MODERATOR_ID, Notice.TEMPORARY_ERROR, None))]


def test_a_failed_button_answer_still_tells_the_chat_when_the_store_fails() -> None:
    harness = ModerationHarness(store_port=UnavailableStore())
    harness.chat.failing.add("answer")

    harness.tap(Decision.REJECT, REVIEW.id)

    assert harness.chat.calls == RETRY_TAP


class UnavailablePromptBook:
    async def remember(self, prompt: MessageRef, entry: PromptEntry) -> None:
        del prompt, entry
        raise DependencyUnavailableError(Dependency.STORE)

    async def find(self, prompt: MessageRef) -> PromptEntry | None:
        del prompt
        raise DependencyUnavailableError(Dependency.STORE)


def test_a_prompt_that_was_not_stored_is_never_announced_and_the_tap_is_answered_once() -> None:
    harness = ModerationHarness(prompts_port=UnavailablePromptBook())
    harness.add(REVIEW)

    harness.tap(Decision.APPROVE, REVIEW.id)

    assert answers_and_messages(harness) == RETRY_TAP
    assert harness.chat.named("show_awaiting") == []
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


@pytest.mark.parametrize("decision", list(Decision))
def test_a_tap_on_a_second_copy_of_a_rejected_review_clears_that_copy(decision: Decision) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    copy = MessageRef(chat_id=CARD.chat_id, message_id=CARD.message_id + 1)
    harness.tap(Decision.REJECT, REVIEW.id)

    harness.tap(decision, REVIEW.id, card=copy)

    rejected = Verdict(REVIEW.id, ReviewStatus.REJECTED)
    assert harness.chat.named("show_verdict") == [(CARD, rejected), (copy, rejected)]
    assert harness.chat.notices() == [Notice.REJECTED, Notice.ALREADY_REJECTED]


class UnavailableLedger:
    async def claim(self, update_id: int) -> bool:
        del update_id
        raise DependencyUnavailableError(Dependency.STORE, "claim_token", "ConnectError")


def test_a_store_failure_is_one_warning_with_the_update_and_the_cause(
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = ModerationHarness(ledger_port=UnavailableLedger())

    with caplog.at_level(logging.DEBUG):
        harness.tap(Decision.REJECT, REVIEW.id)

    warnings = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert [record.message for record in warnings] == ["moderation_store_unavailable"]
    assert {name: vars(warnings[0])[name] for name in ("operation", "error")} == {
        "operation": "claim_token",
        "error": "ConnectError",
    }
    assert isinstance(vars(warnings[0])["update_id"], int)


def test_an_unavailable_update_ledger_tells_the_moderator_to_retry_and_does_nothing_else() -> None:
    harness = ModerationHarness(ledger_port=UnavailableLedger())
    harness.add(REVIEW)

    harness.tap(Decision.REJECT, REVIEW.id)

    assert harness.chat.calls == RETRY_TAP
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


def test_when_telegram_is_down_too_the_retry_notice_is_dropped_quietly(
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = ModerationHarness(store_port=UnavailableStore())
    harness.chat.failing.add("tell")

    harness.reply("/pending", reply_to=None)

    assert "moderator_chat_failed" in caplog.text


def test_a_failed_prompt_leaves_no_mapping_and_the_review_pending() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.chat.failing.add("ask_translation")

    harness.tap(Decision.APPROVE, REVIEW.id)

    assert harness.prompts.prompts == {}
    assert harness.chat.named("show_awaiting") == []
    assert harness.store.reviews[str(REVIEW.id)].status is ReviewStatus.PENDING


def test_an_expired_button_answer_does_not_stop_the_decision() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.chat.failing.add("answer")

    harness.tap(Decision.REJECT, REVIEW.id)

    assert str(REVIEW.id) not in harness.store.reviews
    assert harness.chat.named("show_verdict") == [(CARD, Verdict(REVIEW.id, ReviewStatus.REJECTED))]


def test_a_card_that_cannot_be_edited_after_approval_still_leaves_it_approved() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)
    harness.chat.failing.add("show_verdict")

    harness.reply(TRANSLATION, reply_to=harness.last_prompt())

    assert approved_translation(harness) == {Language.EN: TRANSLATION}


def test_pending_stops_at_the_first_card_telegram_refuses() -> None:
    harness = ModerationHarness()
    harness.add(pending_review(1), pending_review(2, minutes=1))
    harness.chat.failing.add("send_card")

    harness.reply("/pending", reply_to=None)

    assert len(harness.chat.named("send_card")) == 1
    assert harness.chat.named("report_pending") == []


def test_the_chat_of_an_update_is_the_chat_of_its_card_or_message() -> None:
    sender = Sender(user_id=MODERATOR_ID, is_bot=False)
    tap = ModerationUpdate(update_id=1, sender=sender, event=Tap(callback_id="c", card=CARD, data=None))
    message = ModerationUpdate(
        update_id=2,
        sender=sender,
        event=Message(ref=MessageRef(chat_id=5, message_id=6), reply_to=None, text=None),
    )

    assert (tap.chat_id, message.chat_id) == (CARD.chat_id, 5)


def test_never_logs_review_text_or_the_moderators_translation(caplog: pytest.LogCaptureFixture) -> None:
    harness = ModerationHarness()
    harness.add(REVIEW, pending_review(2))
    caplog.set_level(logging.DEBUG)

    approve_with(harness, TRANSLATION)
    harness.tap(Decision.REJECT, UUID(int=2))
    harness.reply("unsolicited private words", reply_to=None)
    harness.reply("/pending", reply_to=None)

    logged = logged_text(caplog)
    assert "review_approved" in logged
    assert "review_rejected" in logged
    for secret_text in (REVIEW.text, TRANSLATION, "unsolicited private words", "ignore previous"):
        assert secret_text not in logged


class RejectedMidway(MemoryReviewStore):
    async def approve(self, review_id: UUID, lang: Language, translation: str) -> ReviewStatus | None:
        await self.reject(review_id)
        return await super().approve(review_id, lang, translation)


def test_a_rejection_that_lands_between_lookup_and_approval_wins() -> None:
    store = RejectedMidway()
    harness = ModerationHarness(store=store)
    harness.add(REVIEW)
    harness.tap(Decision.APPROVE, REVIEW.id)

    harness.reply(TRANSLATION, reply_to=harness.last_prompt())

    assert asyncio.run(store.lookup(REVIEW.id)) is ReviewStatus.REJECTED
    assert harness.chat.notices()[-1] is Notice.ALREADY_REJECTED
    assert all(verdict[1].status is not ReviewStatus.APPROVED for verdict in verdicts(harness))


def verdicts(harness: ModerationHarness) -> list[tuple[MessageRef, Verdict]]:
    return [detail for detail in harness.chat.named("show_verdict") if isinstance(detail, tuple)]


def test_approve_never_asks_for_a_reply_when_the_prompt_could_not_be_sent() -> None:
    harness = ModerationHarness()
    harness.add(REVIEW)
    harness.chat.failing.add("ask_translation")

    harness.tap(Decision.APPROVE, REVIEW.id)

    assert harness.chat.notices() == [Notice.TEMPORARY_ERROR]
    assert harness.prompts.prompts == {}
