# Backend engineering guide

How the API in `apps/backend/` is written. It prescribes structure, principles and practices; the
companion files in this folder are normative where they are more specific:

- [`api-contract.md`](api-contract.md) — the endpoints, shapes and error codes.
- [`testing.md`](testing.md) — what to test and what not to.

## The one thing to remember

The site is static. The API exists for a small set of jobs — accept and moderate visitor reviews,
translate approved ones, forward questions for the psychologist, count unique visits — and runs as **Python Vercel Functions on the Hobby
plan**, next to the static site on the same origin. Upstash Redis is the only store.

Everything follows from that: functions are stateless and short-lived, every request is cheap,
abuse is the main operational risk (a flood pauses the project), and visitor privacy is a hard
requirement, not a feature.

## Layout and deployment

The API is the `apps/backend` package of the monorepo. Paths below are relative to `apps/backend/` unless
they start with `apps/` or `.claude/`; every `make` target runs from there.

```
api/index.py                       the one Vercel Function: app = create_app()
src/neuroctivity/
  domain/                          pure rules: review, status machine, visitor hash
  application/                     use cases + ports (interfaces)
  infrastructure/                  adapters: Upstash, Turnstile, Telegram Bot API, clock
  transport/                       FastAPI routers, request/response models, error mapping
  config.py                        Settings (pydantic-settings, environment only)
  main.py                          composition root: create_app()
  openapi_export.py                make openapi / make openapi-check
  telegram_webhook.py              make telegram-webhook / -info / -delete (registers the bot)
tests/
vulture_whitelist.py               names only Pydantic or the live tests use
pyproject.toml  uv.lock  .python-version  Makefile  package.json
```

`package.json` holds no dependencies. It only wraps the `make` targets (`dev`, `gate`, `openapi`,
`audit`) so Turborepo can run them from the repo root (`pnpm dev`, `pnpm backend:gate`).

- `api/index.py` is the entrypoint of the `backend` service in the root `vercel.json`
  (`api.index:app`). There is exactly one, and Vitest guards in `apps/web`
  (`api-rewrites.test.ts`, `vercel-services.test.ts`) fail if another appears or the entrypoint
  drifts. Keep it to the two lines above.
- Vercel's Python builder installs the `neuroctivity` package and its locked runtime dependencies
  from `pyproject.toml` and `uv.lock` with `uv sync --frozen --no-dev --no-editable`. Dev
  dependencies never ship.
- **Deployment is Vercel Services (Beta).** One project, preset Services, Root Directory the repo
  root. `vercel.json` routes `/api` and `/api/*` to this service with the original path, so on
  Vercel the app sees `/api/reviews`, never `/api/index?__path=…`. There is no forwarded-path
  handling any more (BRA-33).

### Routing `/api/*` to one app (BRA-6, BRA-33)

Services hands the app the original path and query
(https://vercel.com/docs/services/routing: "The service receives the original request path"), and
adds no parameter. Vercel's Python runtime (`vercel/vercel` → `python/vercel-runtime`) runs the app
under a vendored uvicorn, which builds the scope from the request line: `scope["path"]` is the
**decoded** path, `scope["raw_path"]` the path bytes **as received** (without the query) and
`scope["query_string"]` the raw query. No header is involved. So:

1. FastAPI routes `scope["path"]` as it is; there is no rewrite to undo. Any unknown path,
   `/api/index` and `/api/index.py` included, is `404` in the error envelope with `no-store`
   (`redirect_slashes=False`, so a trailing slash is `404` too).
2. `__path` and `__api_path` are ordinary parameter names: on the cached `GET`s they are
   `422 unknown_field` like any unknown parameter, never stripped. The forwarded-path middleware
   (`RestoreForwardedPath`, BRA-6 / BRA-27) existed for the Next.js preset, where Next rewrote
   `/api/*` to `/api/index?__path=…`. Under Services nothing sent that shape any more, and the only
   thing the middleware still did was answer it when a **client** sent it:
   `/api/index?__path=reviews&lang=ru`, `/api/index.py?…` and `/api/reviews?__path=reviews&lang=ru`
   were each `200` and a separate CDN entry for the same list (BRA-33). It was removed, not
   restricted: nothing in a request tells a platform rewrite from a forged one. Do not bring it
   back; if Next ever fronts the API again, routing needs a design in which every request has one
   URL.
3. The cached `GET`s answer `200` for **one canonical URL** only (BRA-26, BRA-33,
   `transport/canonical_query.py`, `require_canonical_url`). The route dependency runs after the
   query is validated, so anything invalid is still the normal `422`. Then a valid request whose
   raw query differs from the canonical form of the validated request (percent-encoding, empty
   segments), **or whose `raw_path` contains a `%`**, gets `308` to the canonical URL, built from
   the route constants and the validated values, never from the request, with `no-store`, an empty
   body and no Redis call. `HEAD` gets the same, through `AnswerHeadAsGet`. Since BRA-31 the list
   has a single parameter (`lang`), so a canonical query has no order or default left to vary; the
   removed `limit` is an unknown parameter (`422`), never a redirect. Rules per case:
   `api-contract.md` → "Canonical query form"; every URL variant in "Cache keys (BRA-31, BRA-33)".

**Why a `%` in `raw_path`, and nothing stricter.** Vercel's CDN does not normalise
percent-encoding in the path before its cache lookup (production, BRA-33: `/api/%72eviews?lang=ru`
is a `MISS` next to a cached `/api/reviews?lang=ru`), while uvicorn decodes the path before
routing, so every encoded spelling of `reviews` or `stats` was routed, answered `200` and cached on
its own. A canonical URL uses only `[a-z/]` in its path and `[a-z=&]` in its query, so it never
contains a `%` and the check can never redirect it to itself, whatever the runtime puts into
`raw_path`; no layer that encodes or sorts it can turn it into a loop either. Rejected: comparing
`raw_path` byte for byte with the canonical path (any difference in how the runtime fills
`raw_path` for a canonical request would make every canonical URL redirect to itself), and `404`
for an encoded path (the request has exactly one meaning, so it gets the same `308` as an encoded
query). A scope without `raw_path` is judged by its query alone.

**What this depends on.** The check works only while the runtime passes the path to the app still
encoded. Production shows it does (`/api/reviews%3Flang=ru` is the app's `404`: had Vercel decoded
the path first, the `%3F` would have become a query and the list would have answered), but it does
not exclude a platform that decodes only unreserved characters (`%72` → `r`). Then `raw_path` holds
no `%`, the check never fires, and encoded paths are `200` and cacheable again, with nothing in the
app able to see it. The post-deploy curls of the BRA-33 report are the check
(`/api/%72eviews?lang=ru` must be `308`); the fallback would be an edge rule (a Vercel Firewall
custom rule denying a `%` in an `/api/` path), not code. Whether Hobby has it and whether the rule
sees the raw path are not verified.

Rejected: one file per path (unknown paths become Next's HTML 404, every file cold-starts
separately). Vercel Services, first rejected as Beta, became the deployment once the apps moved
into `apps/web` and `apps/backend`: without it one project could not build both.

## Guiding principles

1. **The contract is the boundary.** The Pydantic models are the contract and generate the
   OpenAPI schema. Validate every request against them on the way in and every response on the way
   out.
2. **Fail loud internally, fail gracefully externally.** Internally: crash on programmer error,
   log with context. Externally: never leak a stack trace; always return the documented error
   envelope with a stable `code`.
3. **Smallest surface that satisfies the contract.** Do not add endpoints, fields, headers or
   config the contract does not require.
4. **Privacy by construction.** If a value would let someone identify a visitor, it is not stored.

## Architecture: ports and adapters

Dependencies point **inward only**. The inner layers know nothing about HTTP, Redis, Turnstile
or Telegram.

```
        ┌───────────────────────────────────────────┐
        │  Transport (inbound adapters)              │   FastAPI routes, request models,
        │   ┌───────────────────────────────────┐    │   error envelope, status codes
        │   │  Application                       │    │   use cases: submit review,
        │   │   ┌───────────────────────────┐    │    │   moderate review, record visit
        │   │   │  Domain                    │    │    │   review, status machine,
        │   │   │  (pure business rules)     │    │    │   visitor hash, limits
        │   │   └───────────────────────────┘    │    │
        │   └───────────────────────────────────┘    │
        │  Infrastructure (outbound adapters)         │   Upstash, Turnstile, Telegram,
        └───────────────────────────────────────────┘   clock
```

- **Domain** — the review and its invariants (rating range, text limits, no links), the status
  machine, the visitor-hash rule. Pure: no I/O, no clock reads, no randomness pulled in directly —
  those are passed in. import-linter enforces it.
- **Application** — orchestrates a use case by calling _ports_ (interfaces it defines): a
  `ReviewStore`, a `HumanCheck` (Turnstile), a `ReplayGuard`, a `RateLimiter`, a
  `ModerationNotifier`, the moderation ports (`ModerationStore`, `PromptBook`, `UpdateLedger`,
  `ModeratorChat`), a `QuestionSender`, a `QuestionCounter` and a `VisitCounter` (`application/ports.py`). It does not know which
  provider implements them. The clock, the id factory and the stopwatch are ports too. The
  application decides _what_ to tell the moderator (a `Notice`); the Telegram adapter owns the
  wording (`infrastructure/telegram_messages.py`, Russian).
- **Infrastructure** — the adapters that implement the ports. Swappable without touching the
  core.
- **Transport** — maps HTTP to use-case calls and back. Owns request validation, the error
  envelope and status codes.
- **`main.py` + `wiring.py`** — the composition root. `wiring.py` builds the adapters from
  `Settings` and the use cases from the adapters; `main.py` puts them on `app.state`; route
  handlers read them back through dependencies. Tests pass their own `ReviewEndpoints` (and
  `TelegramEndpoints`) to `create_app` instead; both are built from one `Storage`, so the memory
  backend shares one store between the review endpoints and the webhook.

## SOLID, applied to this service

- **S** — validating a review, verifying Turnstile, limiting the rate, storing, notifying the
  moderator and moderating are separate units. The thing that talks HTTP is not the thing that
  calls Redis is not the thing that calls Telegram.
- **O** — a new language or a new moderation action extends a registry or a table; it does not
  edit a switch every path flows through.
- **L** — a fake adapter used in tests honours the same contract as the real one: same error
  types, same timeout semantics, same output shape.
- **I** — ports are shaped by what the application needs. The moderator chat needs "show this
  card, ask for a translation, tell the moderator this notice", not a Bot API client.
- **D** — use cases receive their ports. Never construct a Redis client or an HTTP client inside
  domain or application code.

## Boundaries and validation

The system boundary is where trust changes. Validate hard there, trust freely inside.

- **Inbound:** every body, query parameter and header is validated before any work starts.
  Unknown fields are rejected. A JSON body is parsed strictly (`transport/strict_json.py`, the
  reviews router's `route_class`): UTF-8 only, no byte order mark, no repeated key (BRA-20); the
  standard parser would guess UTF-16/32, accept a BOM and keep the last of two values. Unknown
  names echoed in an error have every unprintable character replaced (`error_handlers.printable`).
  Text is trimmed before length checks. Bad input →
  `422 validation`, never a 500.
- **Turnstile first:** a write without a verified token is rejected before it touches Redis or
  the rate limiter's budget for valid requests.
- **Outbound to the client:** the response model is the contract; a pending or rejected review
  can never be serialised into the public list.
- **Provider output is untrusted:** Turnstile and Telegram can return malformed, unexpected or
  hostile data. Parse it into domain types at the adapter; never pass raw
  provider output through.
- Keep SDK types out of the domain. Map them at the adapter.

## Review text is data, never instructions

- A review is stored and returned exactly as the visitor wrote it (after trimming). It is
  rendered as plain text by the site — never as HTML or Markdown.
- The moderator's card shows the review as **plain text** (no `parse_mode`, link previews off), so
  nothing in it can format or inject into the Telegram message.
- The **author name** (BRA-40, required since BRA-42) is data the same way: validated with the
  text's normalization plus whitespace collapsed to one space (`validated_name`, at most 50 code
  points, no links; blank after normalization is `RuleViolation.REQUIRED`, and the normalization
  removes the blank look-alikes and empties a value with no visible character, BRA-43, removes
  the non-characters and reserved default-ignorables, BRA-50, and starts the value at its first
  visible character, BRA-51), stored as written, shown on the card under an `Имя:` label, alone
  on the next line after the fixed prefix `│ ` (BRA-51). A normalized name has no line break, so
  everything from the prefix to the end of that line is the name and nothing in it can pass for
  another card line; quotes could be closed from inside (`Анна» Язык: английский «x`), and
  escaping the closing quote would miss look-alikes such as `≫` and show the moderator a name
  other than the published one. On its own line a right-to-left name cannot mix with the rating
  or the id, and a visitor who types `не указано` (`│ не указано`) is never mistaken for a review
  without a name. The card is plain text, so nothing is escaped. The name is **never translated**: `publish()` returns it unchanged in both languages. The
  moderator cannot drop a name and keep the review; an unacceptable name means rejecting the
  review. `ReviewSubmission.name` is a plain `str`, so a new review always has one;
  `StoredReview.name` and `PublishedReview.name` stay `str | None` because reviews submitted
  before BRA-40, or with a blank name before BRA-42, have none. `Имя: не указано`, on one line
  without the prefix, on the card and a list item without `name` exist only for those legacy reviews; never remove that path or the
  legacy-hash and legacy-member compatibility while such a review can still be stored. The
  transport checks the name before Turnstile: a model validator turns an absent `name` key into
  `null`, and `normalize_name_input` raises `required` for `null` or a blank result, so every
  blank name is one reason and is reported together with the other fields' errors.
- **Stored values are never normalized again.** A rule change (BRA-43) applies to new
  submissions only. A name or text stored earlier that the current rule would refuse (only Hangul
  fillers, a lone combining mark) is not rewritten and not re-validated on read: `parse_review`
  checks only the stored bounds, so it loads, is approved and is listed as stored, and the card
  shows it after the prefix (`│ ㅤ`, `│ ́Anna`), which makes the blank look visible to the
  moderator. The same holds for BRA-50 and BRA-51: a stored value with a non-character or a
  leading mark is listed and approved unchanged.
- The translation is written **by the moderator**, on approval (BRA-7); there is no model. It is
  still validated as text input with the domain rules of a review (`validated_translation`: the
  same normalization, one pass, at most 1000 code points, no links) except the minimum, which is **2**
  characters, because a short review can have a shorter translation. A translation that breaks a
  rule is refused and the moderator is asked again; the review stays pending.
- A translation **identical to the original** is refused the same way, with its own notice
  (`Notice.SAME_AS_ORIGINAL`, BRA-23): `is_untranslated` compares both texts after the shared
  normalization and `casefold()`. It applies only when the normalized original contains a letter
  (read after normalization, so a legacy original whose only "letter" is a Hangul filler counts
  as having none): a review of
  emoji, digits or symbols alone (`👍👍👍👍👍👍👍👍👍👍`, `10/10 !!!`) reads the same in both
  languages, and refusing it would make it impossible to approve.

## The review lifecycle: a state machine

```
           approve
 pending ───────────▶ approved
    │
    └───────────────▶ rejected
           reject
```

- `pending` is the only initial state, and the only state with outgoing transitions. The guard is
  the store's: `approve_review` and `reject_review` are Lua scripts that act only when the status
  is `pending` and otherwise return the current status, which the use case reports as "already
  approved / rejected". The memory store has the same semantics and runs through the same
  contract suite.
- `approved` needs the moderator's translation: the review becomes `approved` together with its
  `translation_<other language>`, in one script. There is no "approved without translation".
- `rejected` is a **tombstone**: `rating`, `text`, `lang`, `name` and any translation are deleted, only
  `status` and `created_at` stay, with a 30-day TTL, so a repeated or stale tap can still answer
  "already rejected" (privacy over audit: rejected content has no reason to exist).
- Only `approved` reviews are readable through the public API.
- **Nothing removes or edits an approved review.** `approved` has no outgoing transition:
  `approve_review` and `reject_review` return the current status untouched when it is not
  `pending` (tested on the hash, both indexes and the projection), `create_review` refuses an
  existing id, and no other script touches `review:*` or `reviews:*` except `list_pending`, which
  removes from `reviews:pending` only an id that has no hash at all (BRA-23)
  (`test_the_scripts_that_write_are_exactly_the_reviewed_ones` lists the writing scripts). The
  public list reads a projection of approved reviews (`reviews:published`, see "Redis") that is
  only correct because of this. **Any future code that edits or removes an approved review**
  (unpublish, a translation fix, GDPR erasure) **must update `reviews:published` in the same
  script**, and extend the writing-scripts test.

## Moderation through Telegram (BRA-7)

One bot, one group chat: `TELEGRAM_MODERATION_CHAT_ID` is the moderators' group and
`TELEGRAM_MODERATOR_IDS` lists the users who may act in it. The code stays generic (a chat plus
a user allowlist) but nothing group-specific is built; `/pending@BotName` is tolerated.

**Upgrading the group to a supergroup changes its chat id.** Update `TELEGRAM_MODERATION_CHAT_ID` in
Vercel afterwards and redeploy; until then new cards are not delivered to the group and every tap and
message in it is ignored. `/pending` then re-sends the reviews submitted in between.

1. **Card.** After a review is stored, `ModerationNotifier.review_submitted(review)` sends a card:
   rating, the author's name, original language, time, short id, the review text, and the buttons Approve / Reject
   (callback data `m:a:<uuid>` / `m:r:<uuid>`, 42 bytes of Telegram's 64). The call has a 3 s
   timeout; any failure is `NotificationFailedError`, logged as `moderation_notify_failed` with the
   review id, and the visitor still gets `202`. Without Telegram configuration (previews, local
   runs, or a production that lacks it) the notifier is `UnconfiguredModerationNotifier`: a startup
   warning `moderation_notifier_unconfigured` with the missing names, then
   `moderation_notify_skipped` (review id only) per review. Nothing is lost: `/pending` re-sends.
2. **Approve** sends a force-reply prompt that replies to the card, stores
   `tg:prompt:{chat}:{message}` → review id + card (7 days), acknowledges the tap, then marks the
   card "awaiting translation" with both buttons kept. The tap is acknowledged only after the prompt
   exists **and is stored** (BRA-37), so the moderator is never asked to reply to a prompt the bot
   does not know; if either fails the answer is "temporary error". Tapping again sends another
   prompt; the first valid reply wins.
3. **The reply** to a prompt is the translation. It is validated, then `approve_review` runs. The
   card is edited to the approved state (buttons removed) and the bot confirms. A reply to a prompt
   is always a translation, even when it starts with `/`; commands count only outside prompt
   replies. Text that is not a reply, a reply to something else or to an expired prompt, a
   non-text reply, a second reply, a reply after a decision and a translation identical to the
   original each get a short notice and change nothing.
4. **Reject** runs `reject_review` and edits the card to "rejected" **without the review text**.
5. **`/pending`** re-sends the 10 oldest pending reviews as fresh cards, then "N pending, M shown".
   It checks a 5 s budget after each card, so it always makes progress and stops before the
   function's time runs out. Old cards keep working: every tap reads the current state, and a tap
   on a decided review clears that card's buttons. An id in the pending index whose hash is gone (an
   **orphan**: deleted by hand, or left by an interrupted older write) is removed from the index in
   the same script and not counted (BRA-23), so the total is what can be shown. Only the page that
   is read is checked; orphans further back are counted until a `/pending` reaches them. A damaged
   or decided hash is kept and counted: it holds data, and deleting it is not the read path's call.
   The script returns how many ids it removed, and a call that removed any logs one
   `pending_orphan_removed` warning with `count` only (BRA-35), at no extra Redis command. If the
   script ran but its answer never arrived, the removal is not logged: that call is logged as
   `moderation_store_unavailable` with `operation: list_pending`. Accepted (BRA-37): only an index id
   with no hash was removed, so no data is lost, and reporting it later would need a stored counter.

**Known gap: copied cards keep the text (BRA-34, open, deferred).** Each `/pending` sends a fresh copy
of every pending card, and a card's message id is not stored. A reject edits only the card that was
tapped, so the other copies keep the review text, the author's name and their buttons, in a group
that several people read. What limits it:

- Extra copies exist only for reviews that a `/pending` re-sent.
- A moderator's tap on any button of a leftover copy reads the current state and clears that copy,
  also after the tombstone expired (`/help` says so;
  `test_a_tap_on_a_second_copy_of_a_rejected_review_clears_that_copy`).
- Turn on the group's auto-delete timer (one week). It also covers what no card tracking would: a
  moderator's own translation message for a review rejected later. `/pending` restores a card that
  expired while its review was waiting. Not verified: that the timer covers the bot's messages; it
  does not touch messages sent before it was turned on.

The card tracking recorded in BRA-34 (`tg:card:{review}` swapped with `SET … GET` whenever a card is
sent, the previous copy edited to a stub, `GETDEL` on a decision) is not built. Its Redis cost is
small (+2 commands per submit, per card re-sent and per decision), but a group allows a bot 20
messages a minute (https://core.telegram.org/bots/faq) and a `/pending` of 10 cards would add up to
10 edits to its 11 messages. Whether edits count is not documented; a refused edit would leave a copy
with its text and no longer tracked. Cards sent before such a change could not be found either.
Deleting instead of editing is limited to 48 hours by the Bot API. Reconsider it if `/pending`
becomes routine or people other than moderators join the group.

**Interrupted update: accepted, not fixed (BRA-23).** The `update_id` is claimed before the use
case runs. If the function is killed mid-update (timeout, crash), Telegram retries the update and
the retry is dropped as a duplicate; the moderator taps or replies again. The claim is not released
on failure:

- A killed function runs no more code, so it cannot release anything.
- A failure the use case catches (Redis, Telegram) already answers `200` and tells the moderator to
  retry, so Telegram does not resend it; releasing there would change nothing.
- Releasing on an unexpected exception would make Telegram redeliver a deterministic bug until it
  gives up, each time costing an invocation and Redis commands.
- The only real fix is a two-phase claim (a short "in progress" claim, then the 24 h one after
  success): +2 commands per update, and correct only if its TTL is longer than the function's
  maximum duration and shorter than Telegram's first retry, neither of which is documented.

The trade-off is double processing against a lost tap. Double processing would be harmless,
because every action is guarded by the status machine (a second reject says "already rejected", a
second approve tap sends another prompt). A lost tap costs the moderator one more tap, and the card
keeps its buttons until a decision. Pinned by
`test_an_update_that_failed_unexpectedly_is_not_processed_again_on_telegrams_retry`.

**Webhook checks, in order** (`transport/telegram.py`): missing configuration → `503`; the
`X-Telegram-Bot-Api-Secret-Token` header compared with `hmac.compare_digest` → a wrong or missing
secret is the same `404 not_found` as an unknown path and costs no Redis call; after that every
answer is an empty `200`, including malformed and unsupported updates, strangers and failures,
because Telegram retries anything else. Then the allowlist (chat id, user id, not a bot) — still
no Redis call — then the `update_id` claim (`tg:update:{id}`, 24 h, Telegram's own retention),
then the use case. If Redis fails mid-way the moderator is told to try again; the tap or reply is
the retry. A tap gets the notice twice (BRA-37): as the callback answer, so the button stops
spinning, and as a chat message, because the toast vanishes and an old callback can no longer be
answered. Nothing that can fail in Redis runs after a tap's success answer, so a callback is answered
once; keep that order. The route is `include_in_schema=False`: it is not part of the public contract or the
generated frontend types.

**Logs** carry event names, review ids and update ids; never the token (it is in the Bot API URL,
so `httpx`/`httpcore` loggers are raised to WARNING), the webhook secret, a Telegram error
description, the review text, the translation or a stranger's id.

**Which environment runs the real bot.** A bot has exactly one webhook, and preview deployments
are behind Vercel Deployment Protection, so only **Production** runs the real bot. Previews carry
no `TELEGRAM_*` variables. Locally, use a **separate test bot** from @BotFather, `make run` with
its variables, a tunnel (`cloudflared tunnel --url http://127.0.0.1:8000`) and
`make telegram-webhook URL=https://<tunnel>/api/telegram/webhook`. Pointing a bot at a preview
would need the protection-bypass secret in the webhook URL; do not do it.

## Rate limiting and abuse

- Every visitor write (`POST /api/reviews`, `POST /api/visit`, `POST /api/questions`) is
  rate-limited. Over the limit → `429 rate_limited` with `Retry-After`.
- **Questions are limited globally, not per client** (the customer's decision, BRA-58): one hourly cap
  for the whole site instead of a budget per address; see "Questions for the psychologist".
- In front of the function, one Vercel Firewall rule limits each address on every `/api/` path
  except the Telegram webhook ("Vercel Firewall rate limit on `/api/*`" under "Visit counter").
- **`POST /api/visit` is exempt from Turnstile** (explicit decision, BRA-8): a human check on every
  page load would put the widget and its CSP on every page and cost a Cloudflare call per view, for
  a vanity number. It keeps a per-address request cap and a new-visitor cap, both inside its one
  script, plus the bot and `Sec-Fetch-Site` filters; see "Visit counter".
- **The Telegram webhook is exempt** from Turnstile and the rate limit (explicit decision, BRA-7):
  it is called by Telegram, not a browser, and is authenticated by the secret header and the
  moderator allowlist instead. A wrong secret is refused before any Redis call, so it costs
  nothing but the invocation.
- The limit key is `HMAC-SHA256(CLIENT_HASH_SECRET, address group)` (`domain/client.py`), never
  the raw IP. The address is the last value of `x-vercel-forwarded-for`; see
  [`api-contract.md`](api-contract.md) → "Rate limits".
- For reviews, Turnstile runs before the limiter, so only a visitor who passed the human check
  spends budget, and each token is claimed once in Redis because Cloudflare's own reuse check is
  eventually consistent.
- Limits, windows and TTLs are configuration values, not literals.
- Prefer failing closed: if the rate limiter or Turnstile cannot answer, the write is refused. The
  one exception is the visit counter, which answers `204` without counting when Redis is
  unreachable (BRA-28): it writes nothing, so failing open grants nothing.

## Privacy

- **No raw IP address or User-Agent is ever stored or logged.** The visit counter feeds a
  HyperLogLog with `HMAC(daily salt, address group ‖ User-Agent)`; rate-limit keys use a hash as
  well.
- The daily salt is `HMAC(CLIENT_HASH_SECRET, "visit-day:" + UTC date)`: derived, never stored. That
  alone protects only against someone without the secret, who could otherwise recompute any day's
  salt. The real guarantee is retention: a day's HyperLogLog is **deleted** when it is folded into
  the total, so only the current day's exists. Its registers hold a bucket index and a run length
  per hashed visitor, not the hash; with the secret, a dump and a candidate IP + User-Agent, one
  could only run a weak membership test against today.
- No cookies, no fingerprinting beyond the hash above, no third-party analytics.
- Logs never contain a Turnstile token, a secret, a raw IP or a full review text.
- The contact of a question (BRA-62) is personal data: it goes to the team's Telegram group and is never
  stored or logged.

## Error handling

- One error envelope for every response that is not a success, including Starlette's own 404 and
  405, validation, an oversized body and an unhandled exception:
  `{"error": {"code", "message", "fields"?: [{"field", "message", "reason"}]}}`. The codes and
  reasons are the enums `ErrorCode` and `FieldReason` in `transport/errors.py`; their list is in
  [`api-contract.md`](api-contract.md). Do not invent one outside it.
- The client maps `code` and `reason` to translated messages and never renders `message`.
- Conversion happens in one place: `transport/error_handlers.py` (typed errors, validation,
  Starlette HTTP errors) and `ContainUnhandledErrors` in `transport/middleware.py` (anything
  else). Domain and application code raise typed errors; the mapper picks the status and code.
- Never leak internal detail. A validation error never echoes the submitted value. An unhandled
  error is logged as `unhandled_error` with the exception **type** and the traceback, never its
  message, which may contain review text or a provider response.
- Every route declares its error statuses with `error_responses(...)`, so they are in the schema
  and the contract tests can check them.

### Middleware order

Outermost first: `ApplyResponseDefaults` (`Cache-Control: no-store` unless the route set one,
`X-Content-Type-Options: nosniff`) → `AnswerHeadAsGet` → `ContainUnhandledErrors` → `LimitBodySize`
(16 KiB, 64 KiB for `/api/telegram/webhook`, whose updates can carry a 4096-character message;
rejects before parsing). `LimitBodySize` applies only to a request that fully matches a route (path
and method); any other request goes on with its body unread, so the router answers `404` / `405` as
it would for a small body (BRA-20). `AnswerHeadAsGet` runs a `HEAD` through the `GET` route, so
validation, `308`, `404`, `405`, `422` and `503` are identical, and drops the body. It also marks
the request in a copy of `scope["state"]` (`transport/head.py`, `answers_head`): after every check
has passed, `list_reviews`, `read_stats` and `read_question_stats` answer a marked request with `head_answer` (status,
`Content-Type` and `Cache-Control` of the `GET`, no `Content-Length`) instead of reading the store
(BRA-38). When BRA-38 was made, Vercel did not cache `HEAD` (BRA-33), so a store read on `HEAD` was
an uncapped per-request cost; it now caches it apart from `GET` (`api-contract.md` → "`HEAD`
(BRA-38)"). Rejected: `405` for `HEAD` (RFC 9110 §9.1 requires it of a general-purpose server; it
breaks link checkers and monitors), an in-process cache (still a read per instance and per cold
start, plus a second staleness window), and separate `@router.head` routes (the dependency list
would be duplicated and could drift, letting a `HEAD` skip a check). The contract, including why
`Content-Length` is omitted, is in `api-contract.md` → "`HEAD` (BRA-38)".

## Resilience

- **Timeouts on every outbound call** (Upstash 2 s, Turnstile 3 s, Telegram 3 s). A function that
  hangs burns the Hobby budget.
- Retries only for transient failures, with backoff, and only where the call is idempotent. The
  webhook does not retry: the moderator does.

## Configuration and secrets

- All configuration from environment variables through `neuroctivity.config.Settings`
  (pydantic-settings). Vercel project settings in production; locally the shell or `make run`.
  `.env.example` lists every name with no value.
- Secrets never in source, never in logs, never in error responses.
- A **malformed** value (for example `API_DOCS_ENABLED=banana`) fails at startup. A **missing**
  provider secret does not stop the app: health and `/api/openapi.json` keep working, and the
  endpoints that need it answer `503 service_unavailable` and log the missing variable names
  (BRA-6 decision).
- `/api/docs` is served only when `API_DOCS_ENABLED=true` and `VERCEL` is unset. Swagger UI loads
  from a CDN the CSP blocks, and the CSP is not loosened for it.

### Environment variables

Names only; `.env.example` lists them, values live in Vercel.

| Variable                                                                       | Required for                 | Notes                                                                                                                           |
| ------------------------------------------------------------------------------ | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`                           | reviews, visits, questions   | from the Upstash database page                                                                                                  |
| `REDIS_KEY_PREFIX`                                                             | reviews, visits, questions   | `[a-z0-9][a-z0-9:_-]{0,39}`; e.g. `prod`, `preview`: one free database, separate data                                           |
| `TURNSTILE_SECRET_KEY`                                                         | review and question `POST`   | a Cloudflare test secret is refused when `VERCEL_ENV=production`                                                                |
| `TURNSTILE_HOSTNAMES`                                                          | optional                     | comma list; when set, the token's hostname must be listed. Leave it empty with test keys (they answer `example.com`)            |
| `TURNSTILE_REPLAY_GUARD`                                                       | optional, default on         | `false` only for previews on test keys; refused in production                                                                   |
| `CLIENT_HASH_SECRET`                                                           | review and visit `POST`      | at least 32 characters, random; rotating it resets every rate bucket and recounts today's visitors                              |
| `REVIEW_CURSOR_SECRET`                                                         | `GET /api/reviews`           | at least 32 characters, random (`openssl rand -hex 32`); signs the list cursors (BRA-46); must differ from `CLIENT_HASH_SECRET` |
| `REVIEW_CURSOR_PREVIOUS_SECRET`                                                | optional                     | at least 32 characters; set only during a rotation, cursors signed with it are still read (see "Cursor secret")                 |
| `REVIEW_LIMIT_PER_HOUR`, `REVIEW_LIMIT_PER_DAY`, `REVIEW_GLOBAL_LIMIT_PER_DAY` | optional                     | defaults 3, 10, 200; each at least 1                                                                                            |
| `VISIT_REQUEST_LIMIT_PER_HOUR`, `VISIT_VISITOR_LIMIT_PER_HOUR`                 | optional                     | defaults 900, 120; each 1 to 1,000,000; per address and clock hour                                                              |
| `QUESTION_GLOBAL_LIMIT_PER_HOUR`                                               | optional                     | default 60, `1`–`1200`; delivered questions per clock hour from the whole site (BRA-58); anything else fails at startup         |
| `STORAGE_BACKEND`                                                              | optional                     | `upstash` (default) or `memory`; `memory` is refused on Vercel                                                                  |
| `CLIENT_IP_SOURCE`                                                             | optional                     | `vercel` (default, `x-vercel-forwarded-for`) or `peer` (local only)                                                             |
| `API_DOCS_ENABLED`                                                             | local only                   | never set on Vercel                                                                                                             |
| `LOG_LEVEL`                                                                    | optional                     | `debug`, `info`, `warning` (default) or `error`, any case; anything else fails at startup. See "Logging"                        |
| `TELEGRAM_BOT_TOKEN`                                                           | webhook, notifier, questions | from @BotFather; `<digits>:<30–100 of [A-Za-z0-9_-]>`                                                                           |
| `TELEGRAM_WEBHOOK_SECRET`                                                      | webhook, notifier            | 32–256 of `[A-Za-z0-9_-]`, random (`openssl rand -hex 32`); registered with `make telegram-webhook`                             |
| `TELEGRAM_MODERATION_CHAT_ID`                                                  | webhook, notifier, questions | where cards and questions go: the moderators' group; update it after an upgrade to a supergroup (the id changes)                |
| `TELEGRAM_MODERATOR_IDS`                                                       | webhook, notifier            | comma list of user ids allowed to act in the group                                                                              |

A missing `REVIEW_CURSOR_SECRET`, or either cursor secret equal to `CLIENT_HASH_SECRET`, disables
only the list: `GET` and `HEAD /api/reviews` answer `503 service_unavailable` and the variable
names are logged (`review_configuration_missing`, never the value); `POST /api/reviews` is not
affected (BRA-46 decision). The equality is checked with `hmac.compare_digest`, so the two
secrets stay domain-separated even if an operator pastes the same value twice; the cursor MAC also
prefixes its input with the label `neuroctivity/review-cursor/v1`.

### Cursor secret (BRA-46)

The list cursor (`api-contract.md` → `GET /api/reviews`) is signed with `REVIEW_CURSOR_SECRET`,
so a client can only send back positions the server issued: a forged or tampered cursor is a
`422` before any Redis call, and the later pages are bounded by the approved reviews × 2 languages
(see "Cache keys"). The codec is `transport/review_cursor.py`: version byte, 6 bytes of
milliseconds, 16 bytes of id, 16 bytes of `HMAC-SHA256(secret, label ‖ payload)`; 39 bytes are
exactly 52 base64url characters, so every accepted string has one byte form and needs no
re-encoding check. Tags are compared with `hmac.compare_digest`, against the current secret and
then the previous one.

- **Where it lives.** Vercel → Project → Settings → Environment Variables, type **Sensitive**,
  with **different values for Production and Preview** (a preview cursor must not open
  production pages). Add it **before** the deploy that needs it: without it the list is `503`.
  Generate it on your own machine and paste it straight into the dashboard (or pipe
  `openssl rand -hex 32` into `vercel env add REVIEW_CURSOR_SECRET production`); never write it to
  a file in the repository, never print it in a log or a terminal you share. `make run` generates
  a random one per run, so local cursors die with the server.
- **Planned rotation.** Set `REVIEW_CURSOR_PREVIOUS_SECRET` to the old value and
  `REVIEW_CURSOR_SECRET` to a new one, then redeploy (Vercel reads variables at deploy time).
  New cursors use the new secret; old ones keep working. Keep the previous secret **at least 7
  days**: that covers a cached later page (`s-maxage` + `stale-while-revalidate` = 2 days) and
  `stale-if-error` (7 days) serving responses that carry old cursors. Then remove it and redeploy.
  While both are set a position can have two cursors, so the later-page cache keys can double.
- **Emergency rotation** (the secret leaked: anyone could sign positions and grow the cache keys
  again). Set only a new `REVIEW_CURSOR_SECRET`, no previous one, and redeploy. Every old cursor
  that is not already cached is a `422` at once; cached pages keep being served until they expire
  (their content is public anyway), and a cached first page hands out old cursors for up to 30
  minutes, so infinite scroll fails on its second page until then. Purge the CDN cache by hand if
  that matters (not verified on Hobby). A browser tab holding an old cursor gets `422` once the
  previous secret is gone; the client restarts from the first page.
- **Not verified:** whether a Vercel deployment purges the CDN cache; the runbook assumes it does
  not.

Missing Telegram variables never block reviews: submissions are accepted and stored, the
webhook answers `503`, and the names are logged (decision BRA-7). Settings errors never echo the
offending value (`hide_input_in_errors`), so a malformed secret does not land in a startup log.

`VERCEL` and `VERCEL_ENV` are read to refuse the unsafe combinations above; they require
"Automatically expose System Environment Variables" in the Vercel project; check that it is on,
or the production refusals cannot fire.

### Redis: client, keys and scripts

Upstash's REST API: one HTTPS request per call. `UpstashEvaluate` posts the `EVAL` command with its
own `httpx.AsyncClient` and uses the official `upstash-redis` package for the headers
(`make_headers`) and for decoding (`format_response`). It does not use the package's `Redis` client
(BRA-37): that sends and decodes in one call, so catching a decoding error there would also hide a
programming error made while sending. The headers go with each request, so a token that cannot be a
header fails the Redis calls and not the start of the app. A test compares the request (method, URL,
headers, body, timeouts) and the decoded answer with `Redis.eval`, so an upgrade of the package that changes either turns it red.

The `httpx.AsyncClient` keeps connections alive, so `UpstashEvaluate`
is built once per function instance by `wiring.py` and lives as long as it; code that owns a
short-lived one (a live test) closes it with `aclose()` in the event loop that used it. There are no
retries and no telemetry, and every call is cut off after 2 s (`BoundedScriptRunner`; the client
itself has no timeout). Only the listed transport, decoding and Upstash errors become `503`; their text is never
logged or returned, only the exception type. A programming error is not disguised as an outage:
`ValueError` and `AttributeError` count as a failure only inside `decoded_answer`, never around the
request or the runner.

Every operation is **one Lua script** (`infrastructure/redis_scripts.py`), so it is atomic and one
HTTPS round trip. It is **not** one billed command: Upstash bills `EVAL` as one command **plus one
for every `redis.call` the script runs** (https://upstash.com/docs/redis/overall/billing). Count a
script's calls on the path it actually takes when estimating cost. The free plan is 500K commands a
month (https://upstash.com/pricing/redis); past it every command fails with
`ERR max requests limit exceeded`, and previews share the same database. What each endpoint does
then is in "Behaviour at the plan limit".

`BoundedScriptRunner` sorts failures into two kinds. It logs neither: both are raised carrying the
script name and the exception type (`operation`, `cause`), and the one log line is written where
the failure is handled (see "Logging"):

- **unreachable** (`StoreUnreachableError`): a transport error, the 2 s timeout, a body that is not
  JSON, or an Upstash reply that **starts with** `ERR max requests limit exceeded` or
  `ERR max daily request limit exceeded` (the quota replies; the text is matched, never logged).
- **any other store failure** (`DependencyUnavailableError`): every other Redis error reply
  (`WRONGTYPE`, a Lua error, `WRONGPASS`, `NOSCRIPT`), a reply that cannot be decoded (not base64,
  not UTF-8, JSON of another shape), or an answer of the wrong shape. These mean a bug, damaged data
  or a broken configuration, so they stay `503` everywhere. An adapter reads every answer inside
  `with reading(SCRIPT):` (`redis_store.py`), which turns a wrong shape into this error with the
  script and the exception type; never raise a bare `DependencyUnavailableError` there. Only a lookup
  differs: it raises `DamagedRecordError` with the review id.

**Damaged stored values (BRA-37).** A `created_at` outside `0`–`MAX_POSITION_MILLISECONDS` or past the
year 9999 makes the record damaged: skipped in a listing (`review_record_skipped`), a
`DamagedRecordError` on lookup. The range is checked before the conversion because Python raises
`ValueError`, `OSError` or `OverflowError` depending on the size. A value that is not UTF-8 is a
damaged record only where the parsers see bytes (fakeredis). In production the whole answer is
decoded first, so **one such value makes every read that includes it a `503`** (a page of the list,
`/pending` or a lookup) until it is removed by hand; the log names the operation and
`UnicodeDecodeError`, not the review. Accepted: our writes are JSON text, so only a write from
outside can store one. Turning base64 off was rejected, because how Upstash renders invalid bytes
then is not documented.

Only the visit counter treats the two differently (it fails open on the first); every other caller
sees a `503` for both, because `StoreUnreachableError` is a `DependencyUnavailableError`.

| Key (after `REDIS_KEY_PREFIX:`)       | Type   | Content                                                                                                                                                                            |
| ------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `review:{uuid}`                       | hash   | `rating`, `text`, `lang`, `status`, `created_at` (ms), `translation_ru`/`_en`, `name` (only when given, BRA-40); a rejected review keeps only `status` + `created_at`, TTL 30 days |
| `reviews:pending`, `reviews:approved` | zset   | review ids scored by `created_at`; approval moves an id from one to the other                                                                                                      |
| `reviews:published`                   | zset   | the public list's projection (BRA-26): one member per approved review holding every display field, scored by `created_at`; rebuildable                                             |
| `tg:prompt:{chat}:{message}`          | hash   | `review`, `card_chat`, `card_message` of a translation prompt, TTL 7 days                                                                                                          |
| `tg:update:{update_id}`               | string | single-use claim of a Telegram update, TTL 24 h                                                                                                                                    |
| `rl:{hour,day}:{client}:{n}`          | string | per-client counter for window number `n`, TTL one window                                                                                                                           |
| `rl:global:global:{n}`                | string | all-clients daily counter                                                                                                                                                          |
| `turnstile:{sha256(token)}`           | string | single-use claim, TTL 300 s                                                                                                                                                        |
| `visits:day:{YYYY-MM-DD}`             | HLL    | the open UTC day's visitor hashes; no TTL, **deleted** when folded                                                                                                                 |
| `visits:meta`                         | hash   | `day` (the open day), `closed` (sum of the final counts of every folded day); permanent                                                                                            |
| `questions:total`                     | string | questions delivered since the counter started (BRA-58); permanent, no TTL                                                                                                          |
| `rl:question-hour:global:{n}`         | string | questions sent or being sent in clock hour `n`, from everybody (BRA-58), TTL one hour                                                                                              |
| `rl:visit-hour:{client}:{n}`          | string | one address in clock hour `n`: the integer `visitors × 2³² + requests` (BRA-28), TTL one hour                                                                                      |

- `create_review` refuses to overwrite an existing id. `list_approved` reads the newest members
  of `reviews:published` with one `ZREVRANGE`, whatever the number of reviews (BRA-26; it used to
  read one hash per review). If the projection is empty it builds it from `reviews:approved` and
  the hashes first, in the same script (see "Approved-list projection").
- `approve_review` / `reject_review` act only on `pending` and return the status they found (empty
  for a missing review); `list_pending` returns the count and the oldest ids with their hashes,
  and removes any id of that page whose hash is missing (one `ZREM` each, BRA-23).
  `approve_review` reads the review with one `HMGET`, writes the hash and both indexes as before,
  and adds the review's member to `reviews:published`.
- `acquire_windows` reads every window with one `MGET` and increments only if all have room, so a
  refused attempt changes nothing. It sets the TTL only when `INCR` returns 1, the window's first
  increment (BRA-26: no `TTL` call). A key left without a TTL is no longer repaired; inside one
  atomic script that cannot happen, and the window number in the key means such a key could
  never count toward a later window.
- `release_windows` gives back what `acquire_windows` took, for a question Telegram did not accept
  (BRA-58). It decrements, and deletes a key that falls below zero: that is a window that expired in
  between, and a bare `DECR` would recreate it without a TTL.
- `record_visit` and `read_visit_stats`: see "Visit counter".
- Everything read back is untrusted: a record with a bad id, rating, language, status, length or
  timestamp is skipped and logged as `review_record_skipped`; an answer of the wrong shape is
  `503`.
- The in-memory adapters (`infrastructure/memory.py`) implement the same ports with the same
  semantics and run through the same contract tests; they serve `make run` and the unit tests.

- No magic numbers: timeouts, limits, TTLs and text bounds are named values.

### Approved-list projection (BRA-26)

`reviews:published` holds one member per approved review: the id, then `status`, `created_at`,
`rating`, `text`, `lang`, `translation_ru`, `translation_en`, `name` (the order of `MEMBER_FIELDS`), each
written as `<byte length>:<bytes>` and joined with `|`. It is built **in Lua** by
`published_member` (no `cjson`: Upstash does not document it) and parsed in Python by
`member_values`, which slices **bytes**, never `str`, because Lua's `#` counts bytes. A `|` or `:`
inside a text needs no escaping. An empty slot is no translation, or no name. A member that does not parse
exactly, or whose fields break the stored-review bounds, is skipped and logged as
`review_record_skipped`, like a damaged hash. The id comes first and all ids have one length, so
reviews with the same `created_at` keep the old order (reverse lexicographic by id), and the
answer is byte-identical to the old read. One set serves both languages; `publish()` still picks
the text.

**Two layouts are read (BRA-40).** `name` is appended **last**, so a member written before BRA-40
(`LEGACY_MEMBER_FIELDS`, 8 fields after the id) is an exact prefix of the new one (9 fields), and
`created_at` stays the second field the scripts score by. The parser picks the layout by the
number of fields; any other count is damaged. A name may hold `|`, `:` and any non-ASCII
character: lengths are bytes, so nothing is escaped.

| Record                                      | Read as                                                     |
| ------------------------------------------- | ----------------------------------------------------------- |
| hash without `name` (legacy, before BRA-42) | no name; `create_review` writes no `name` field when absent |
| hash with `name`                            | that name; more than 50 code points is damaged              |
| member, id + 8 fields (before BRA-40)       | no name                                                     |
| member, id + 9 fields, last slot `0:`       | no name                                                     |
| member, id + 9 fields, last slot filled     | that name                                                   |
| member with any other number of fields      | damaged: skipped and logged                                 |

The hashes and `reviews:approved` stay the **source of truth** (moderation, rollback, rebuild).
The projection is derived from them and can be deleted at any time:

- **Read, first page:** `ZREVRANGE 0 6 WITHSCORES` on the projection (`list_approved`). Empty →
  build it from `reviews:approved` and one `HMGET` per review (`ZADD` in batches of 128), then
  read. With no approved review at all, nothing is built. The script returns a flag and at most 6
  members with their scores; the 7th member only sets the flag (`nextCursor` not `null`) and is
  never sent over REST.
- **Read, a page after a cursor (BRA-46):** `list_approved_after` gets the cursor's score and
  `36:<id>` and runs **one** `ZREVRANGEBYSCORE <score> -inf WITHSCORES LIMIT 0 (7 + 32)`. It skips
  the leading members with the same score whose id is at or above the cursor's (already shown),
  comparing bytes with `string.byte`, not Lua's `<`, which uses `strcoll` and so the locale. Ties
  are ordered by member bytes in Redis, and every member starts with `36:<id>`, so (score, id)
  descending is exactly the set's own order. More than 32 shown ties in one millisecond (not
  reachable under Turnstile and the daily cap) take the overflow path: count the ties with
  `ZREVRANGEBYSCORE <score> <score>`, then `LIMIT skip 7`. Nothing at or below the score and no
  projection (`EXISTS` = 0, after the rollback `DEL`) → rebuild as above, then read again. The
  ticket's `ZCOUNT` design was dropped: it would cost 3 commands a page, this one costs 2.
- **The next cursor** is the position (score, id) of the page's 6th member, read from its score
  and its first field only, so a damaged member at the end of a page is skipped but still moves
  the walk on; one whose id cannot be read fails the read (`503`). `memory.py` orders by the same
  (milliseconds, id) and gives the same pages, checked by a seeded random walk on both stores.
- **Approve** writes the old layout exactly as before (so old code keeps working) **and** the
  projection, then compares `ZCARD` of both sets. Approved reviews are never removed (see the
  state machine), so equal sizes mean equal content; when they differ the projection is deleted
  and rebuilt in the same script.

**Rollout and rollback runbook.**

1. Deploy. No migration step: the first list read (or the first approve) builds the projection
   atomically from the old layout, once (`n + 4` commands plus one per 128 reviews).
2. **Window:** a review approved by **old code** after the projection exists (an in-flight
   request on the previous deployment, or anything approved while rolled back) is **missing from
   the public list until the next approve by new code**, which heals the projection, or until the
   projection is deleted (step 4). It is never lost: the old layout has it.
3. **Rollback** = redeploy the previous version. It reads and writes only the old layout, which
   is complete; it never touches `reviews:published`.
4. **Before rolling forward again**, in the Upstash console (Data Browser → CLI), with the
   environment's prefix (production: the `REDIS_KEY_PREFIX` of Production):

   ```
   DEL <REDIS_KEY_PREFIX>:reviews:published
   ```

   The next read rebuilds it from the old layout. Deleting it is always safe.

**BRA-40 (author name) adds to the runbook.** The hashes stay the old layout plus an optional
`name`, so no migration step is needed, but the member gains a ninth field:

- **After the deploy is live**, run the `DEL` above once. A review approved by an in-flight
  function of the previous version during the switch gets an 8-field member without its name, and
  no `ZCARD` difference heals it. The rebuild reads every name from the hashes.
- **Rolling back from BRA-40** = redeploy the previous version, **then run the `DEL`
  immediately**. The previous version parses exactly 8 fields and skips every 9-field member, so
  the reviews whose member BRA-40 wrote are missing from the list until the projection is rebuilt
  by the previous version. A named review rejected by the previous version keeps its `name` in the
  tombstone until the 30-day TTL ends (that version deletes only the fields it knows).
- **Rolling forward again**: step 4 as before; the rebuild brings the names back.

**BRA-46 (pages) adds nothing to the runbook.** The member format and the keys are unchanged, so
there is **no storage migration and no `DEL` step**, neither after the deploy nor on a rollback.
**Rollback** = redeploy the previous version: it reads the same projection, answers a cursor URL
with `422 unknown_field` and ignores the cursor secrets.

**Follow-ups.** BRA-29 drops the legacy read path once the projection is the only reader, and
replaces the six `HDEL`s of `reject_review` (five before BRA-40) with one.

**Per-language projection: not built, and when to build it.** The member holds the original text
and the translation, so a `lang=` read carries about twice the bytes it returns. Splitting the
projection into `reviews:published:ru` and `reviews:published:en` would halve the bytes per
revalidation, at 2–3 more commands per approve and a record-format migration like the one above
(old and new keys side by side, rebuilt from the source of truth, rollback by `DEL`). BRA-28 chose
the longer cache instead: it cuts the month's bandwidth about 9×, the format change only 2×.
**Trigger:** build it when the list bandwidth from the formula in "Command budget", for the fixed
page at maximum review length, passes **5 GB a month** (half the plan). Since BRA-46 the page is 6
members, not 50, so the figures below (written for 50) are about 8× too high for the first pages. In one region it cannot:
revalidations are capped at the ceiling, which is 3.2 GB. It is passed at about **3× the list's
reach**: 2–3 CDN regions serving the list around the clock, or 3× today's realistic revalidations
in total across regions. More traffic in one region alone only moves the realistic figure towards
that region's ceiling.

### Command budget (BRA-26, BRA-28)

Upstash bills `EVAL` as one command plus one per `redis.call`
(https://upstash.com/docs/redis/overall/billing). Every count below is the path the script
actually takes, asserted in `tests/infrastructure/test_command_costs.py` (a fakeredis runner that
counts each `redis.call`) and measured with `INFO commandstats` on a real Redis 8 (BRA-26, and
again for BRA-28 on 8.10); both agree. `MGET` is counted as **one** command: Upstash does not say
whether a multi-key command is billed per key. If it were, `acquire_windows` would cost what it did
before, never more.

| Operation                                                    |   Before BRA-26 |                 BRA-26 |                  BRA-28 |
| ------------------------------------------------------------ | --------------: | ---------------------: | ----------------------: |
| `GET /api/reviews`, one revalidation, n approved             |    `2 + n` (52) |                  **2** |                       2 |
| `GET /api/reviews`, nothing approved                         |               2 |                      3 |                       3 |
| `GET /api/reviews`, first read after the deploy (migration)  |               — | `n + 4 + ⌈n/128⌉` once |               unchanged |
| `308` / `422` on a non-canonical or invalid query            |               0 |                      0 |                       0 |
| `HEAD /api/reviews` / `HEAD /api/stats`, any query, uncached |           2 / 3 |                  2 / 3 |          **0** (BRA-38) |
| submit: `claim_token` + `acquire_windows` + `create_review`  |           16–19 |              **11–14** |               unchanged |
| — typical (client's first review of the hour, global exists) | 2 + 12 + 4 = 18 |     2 + 7 + 4 = **13** |                      13 |
| — refused by the rate limit, after the claim                 |         2 + 2–4 |                  2 + 2 |               unchanged |
| approve (`approve_review`)                                   |               6 |                      8 |                       8 |
| approve on a settled or missing review                       |               2 |                      2 |                       2 |
| reject (`reject_review`) / lookup / `/pending` with k cards  |  10 / 2 / 3 + k |              unchanged | 11 (BRA-40) / 2 / 3 + k |
| `/pending`, each orphan id it removes (BRA-23)               |               — |                      — |                  **+1** |
| a full approve round (tap 7 + reply 14) / reject round       |         19 / 12 |                21 / 12 |        21 / 13 (BRA-40) |
| visit (`record_visit`), see "Visit counter"                  |        2–7 (+4) |              unchanged |            **2–6 (+4)** |
| stats (`read_visit_stats`)                                   |               3 |              unchanged |                       3 |
| list revalidations a day, per region, at most                |           2,880 |                  2,880 |                 **192** |
| stats revalidations a day, per region, at most               |             288 |                    288 |                  **96** |
| list cache keys any client can create (BRA-31 makes it 2)    |             200 |                    200 |                     200 |

**BRA-58 (questions)**, all asserted in `test_command_costs.py`:

| Question call                                                                | Commands |
| ---------------------------------------------------------------------------- | -------: |
| delivered: `claim_token` 2 + `acquire_windows` 3 + `count_question` 2        |    **7** |
| — the first question of a clock hour (`EXPIRE`)                              |      + 1 |
| Telegram failed: `claim_token` 2 + `acquire_windows` 3 + `release_windows` 2 |        7 |
| over the hourly cap: `claim_token` 2 + `acquire_windows` 2                   |        4 |
| a token already used                                                         |        2 |
| Turnstile refused or unavailable, invalid input, missing configuration       |        0 |
| `GET /api/questions/stats`, one CDN revalidation                             |        2 |
| — served by the CDN, `HEAD`, `308`, `422`                                    |        0 |

At 100 questions a day: `(100 × 7 + 24) × 30` = 21,720 a month at most. The stats, read 2,000 times a
day: at most `96 × 2 × 30` = 5,760 a month per CDN region (120,000 without the CDN). Together
**27,480, 5.5% of the 500K plan**: the realistic total below goes from ≈ 305K to ≈ 332K, the worst
case from ≈ 390K to ≈ 418K. A month with the default cap reached every hour would be
`(60 × 7 + 1) × 24 × 30` ≈ 303K on its own, over the plan together with the rest.

**BRA-46 (pages)** keeps every list read at the cost of the first page:

| List read (BRA-46)                                                    |          Commands |
| --------------------------------------------------------------------- | ----------------: |
| first page (`list_approved`), n ≥ 1 / nothing approved                | 2 / 3 (unchanged) |
| a page after a cursor (`list_approved_after`)                         |             **2** |
| after a cursor, nothing follows, its own review still there           |                 2 |
| after a cursor, nothing at or below its position                      |    3 (`+ EXISTS`) |
| more than 32 shown ties in one millisecond (overflow path)            |                 4 |
| a cursor read after the rollback `DEL`, once                          | `n + 5 + ⌈n/128⌉` |
| a cursor read on an empty store                                       |                 4 |
| a forged, tampered or malformed cursor, any spelling, `GET` or `HEAD` |             **0** |
| `HEAD` on any page                                                    |                 0 |

All asserted in `test_command_costs.py`. The first page (2), a cursor page (2) and the overflow
path (4) were also measured with `INFO commandstats` on a local Redis 8.12 (BRA-46); nothing was
measured on Upstash, where the live integration test (`test_upstash_live.py`) runs only on demand.

BRA-40 adds one `HDEL` (the `name`) to `reject_review` and nothing anywhere else: a name costs no
command on submit, approve, list or rebuild (it rides in the same `HSET` and `HMGET`), asserted in
`test_command_costs.py`.

`acquire_windows` alone: 13 / 10 / 12 before (first ever / repeat / new client) and 8 / 5 / 7 now;
5 plus one `EXPIRE` per window it opens.

**Formula.** The real traffic is unknown, so recompute with it:

```
commands a month = 30 × ( P·c_pv + 2·R·Σ n_l + 3·R·n_stats + 13·s + 21·m )
c_pv  = (c_first + (p − 1)·c_repeat) / p                  visit commands per page view
n     = (A / S) · (1 − e^(−λ·S)), at most 1440 / S         revalidations a day of one cache key
λ     = P · f · share / A                                  requests a minute for that key
bandwidth a month = 30 · R · Σ n_l · b
Σ n_l = n_ru + n_en + Σ n_page                           the two first pages (BRA-31), plus every
                                                          later page requested (BRA-46): at most
                                                          1 revalidation a day each
```

| Symbol       | Meaning                                                      | Value used below              |
| ------------ | ------------------------------------------------------------ | ----------------------------- |
| `P`          | page views a day                                             | 2,000 (an assumption)         |
| `p`          | pages per visitor a day                                      | 3                             |
| `c_first`    | a new visitor's first call (the address's first of the hour) | 6 (7 before BRA-28)           |
| `c_repeat`   | a repeat visit, address already seen this hour               | 4 (5 before BRA-28)           |
| `R`          | CDN regions serving the site                                 | 1                             |
| `A`          | active minutes a day                                         | 840 (14 hours)                |
| `S`          | `s-maxage` in minutes                                        | 15 for the list and the stats |
| `f`, `share` | list fetches per page view; the language's share             | 1; `ru` 0.8, `en` 0.2         |
| `s`, `m`     | reviews submitted, and moderated, a day                      | 10, 10                        |
| `b`          | bytes of one list revalidation over REST (table below)       | 68 KB realistic               |

**Monthly estimate**, 2,000 page views a day, 30 days; revise with real traffic. Every page view
loads the review list (an upper bound until BRA-9 decides) and the footer stats.

- **Visits:** `c_pv = (6 + 4 + 4) / 3 = 4.67`, `2,000 × 4.67 × 30` ≈ **280K** (BRA-26: 5.67, 342K).
- **Review list with the CDN** (`s-maxage=900`): 56 windows of 15 minutes in the active hours.
  `ru`: `λS = 1.9 × 15 = 28.5`, `P(≥ 1) ≈ 1`; `en`: `0.48 × 15 = 7.2`, `P(≥ 1) = 0.999`. About 112
  revalidations a day, 3,360 a month, `× 2` ≈ **6.7K** (BRA-26: 30,900 and 62K).
- **CDN ceiling:** `2 languages × 96` = 192 revalidations a day per region, `× 2 × 30` ≈ **11.5K**
  (BRA-26: 173K).
- **Review list without caching:** `2,000 × 2 × 30` = 120K.
- **Stats:** the footer asks on every page view, so the ceiling is the estimate: `96 × 3 × 30` ≈
  **8.6K** (BRA-26: 26K).
- **Submits** `10 × 13 × 30` ≈ 4K; **moderation** `10 × 21 × 30` ≈ 6K.
- **Visits, worst case:** every page view is a new visitor on its address's first request of the
  hour, 6 commands: `2,000 × 6 × 30` = 360K (BRA-26: 7 commands, 420K).

| Scenario, per month                                   | Reviews list | Visits | Stats | Submit + moderation | Total      |
| ----------------------------------------------------- | -----------: | -----: | ----: | ------------------: | ---------- |
| BRA-26, CDN, realistic                                |          62K |   342K |   26K |                 10K | ≈ 440K     |
| BRA-26, CDN ceiling                                   |         173K |   342K |   26K |                 10K | ≈ 551K     |
| BRA-28, CDN, realistic                                |         6.7K |   280K |  8.6K |                 10K | **≈ 305K** |
| BRA-28, no list caching                               |         120K |   280K |  8.6K |                 10K | ≈ 419K     |
| BRA-28, CDN ceiling                                   |        11.5K |   280K |  8.6K |                 10K | ≈ 310K     |
| BRA-28, worst case: ceiling, every view a new visitor |        11.5K |   360K |  8.6K |                 10K | **≈ 390K** |

The realistic case is 39% under the 500K free plan and the worst case 22% under. The visit
counter is now 92% of the realistic total; the next saving is the frontend's once-a-day flag (see
"Visit counter" → "Optional follow-up"), which would halve it.

The sum `Σ n_l` runs over the list's cache keys. Before BRA-31 every `limit` value was its own key,
so the sum ran over up to 100 keys per language; now it is exactly `n_ru + n_en`. The worst case
under deliberate abuse is in "Cache keys (BRA-31, BRA-33)".

**Bandwidth.** The free plan includes 10 GB of bandwidth a month and 250 MB of data
(https://upstash.com/docs/redis/overall/billing, https://upstash.com/pricing/redis). **Neither page
says whether request bytes, response bytes or both count** (checked again for BRA-28). `upstash-redis`
asks for base64-encoded responses (its default `rest_encoding`), so a response is about 4/3 of the
stored bytes (BRA-32 tracks turning that off). The largest member is `8,296` bytes: id 36, status
8, time 13, rating 1, lang 2, a 1,000-character text and a 1,000-character translation in 4-byte
characters (4,000 each; only one translation slot is ever filled), a 50-character name in 4-byte
characters (200, BRA-40), and 36 bytes of length prefixes and separators.

| One list revalidation                       | Stored bytes | Over REST (×4/3) | Month, BRA-26 (30,900) | Month, BRA-28 (3,360) | BRA-28 ceiling (5,760) |
| ------------------------------------------- | -----------: | ---------------: | ---------------------: | --------------------: | ---------------------: |
| 50 members of the maximum size (fixed page) |       415 KB |           553 KB |                ≈ 17 GB |          **≈ 1.9 GB** |               ≈ 3.2 GB |
| 50 realistic members (≈ 1 KB each)          |        51 KB |            68 KB |               ≈ 2.1 GB |         **≈ 0.23 GB** |              ≈ 0.39 GB |
| 6 members of the maximum size (BRA-46 page) |        50 KB |            66 KB |                      — |                     — |              ≈ 0.38 GB |
| 6 realistic members (BRA-46 page)           |         6 KB |             8 KB |                      — |                     — |              ≈ 0.05 GB |

The bytes per revalidation are what they were; BRA-28 cut how often it happens, and BRA-46 cut a
page from 50 members to 6 (the 7th never leaves the script). Every case is
under the 10 GB at one region. The script source goes with every `EVAL` too: about 1 KB for
`list_approved` and about 0.8 KB for `record_visit`, which is sent with every visit call (about
60K a month, ≈ 60 MB). What would cut the bytes themselves is in "Approved-list projection" →
"Per-language projection".

### Cache keys (BRA-31, BRA-33, BRA-46)

The CDN keys a cached answer on the URL, so every URL that gets a cacheable answer is an entry
that revalidates on its own: at most once per `s-maxage` (15 minutes), so **96 times a day per
CDN region**, each time running the endpoint's Redis commands. Any client can request every key
once per window in every region it can reach. The number of keys per endpoint is therefore part of
the budget, and it is fixed:

| Endpoint                                 |        Cache keys | Commands per revalidation |   Worst case a month, per region |
| ---------------------------------------- | ----------------: | ------------------------: | -------------------------------: |
| `GET /api/reviews`, first pages          |                 2 |                         2 |       `2 × 96 × 2 × 30` = 11,520 |
| `GET /api/reviews`, later pages (BRA-46) | `2 × (⌈N/6⌉ − 1)` |                         2 | `keys × 1 × 2 × 30` = 60 per key |
| `GET /api/stats`                         |                 1 |                         3 |        `1 × 96 × 3 × 30` = 8,640 |
| `GET /api/questions/stats` (BRA-58)      |                 1 |                         2 |        `1 × 96 × 2 × 30` = 5,760 |
| everything else                          |                 0 |                         — |    `no-store`, nothing is cached |

The question stats came later (BRA-58) and are **not** in the figures of the rest of this section:
add 5,760 a month per region. The 500K plan is then exhausted at about 4.8 regions at N = 50 and 2.8
at N = 1,000 instead of 6.2 and 3.2.

**Later pages (BRA-46).** `N` is the number of approved reviews. A later page is keyed by its
signed cursor and the language, and only the server signs cursors, so a client cannot invent a
key: a forged one is a `422` with no Redis call. The hot set is the current chain of pages,
`⌈N/6⌉ − 1` per language. The hard bound is larger: approving an older review shifts every later
boundary by one, so over time **any** approved review can end a page, and a cursor stays valid
after its review is removed. The bound is therefore every review ever approved plus one, per
language (doubled while a previous secret is set during a rotation).

Worst case a month, one region, every page of both languages kept hot, list and stats together
(today's figure before BRA-46: **20,160**); the rest of the worst-case budget is 370K of the 500K:

|                                N approved | Pages per language |       Same policy as page 1 (900 s) | Later pages 6 h |   **Later pages 1 day (chosen)** |
| ----------------------------------------: | -----------------: | ----------------------------------: | --------------: | -------------------------------: |
|                                        50 |                  9 |        112,320 (482K in total, 96%) |          24,000 |                       **21,120** |
|                                       200 |                 34 |       400,320 (770K, over the plan) |          36,000 |                       **24,120** |
|                                     1,000 |                167 | **1,932,480** (3.9× the plan alone) |          99,840 |  **40,080** (410K in total, 82%) |
| bound at 1,000 (every cursor ever issued) |                  — |                               11.5M |            500K | 140,160 (510K in total, 2% over) |

With 15 minutes on every page the list was unaffordable from N ≈ 50; BRA-46 chose a day for the
later pages (`api-contract.md` → "Headers and caching" has the freshness trade-off). Bandwidth at
the maximum review size, N = 1,000, everything hot: ≈ 64 GB a month with 15 minutes, ≈ 1 GB with a
day. A 7-day `s-maxage` would bring the hard bound at N = 1,000 to about 37K; not chosen, because
a late approval would then take up to two weeks to show.

The fixed keys (two first pages, two stats) hold since BRA-33, provided the post-deploy check of encoded paths passes (see "What this
depends on" in "Routing `/api/*` to one app"). `HEAD` has cache entries of its own (production,
BRA-45), and a `HEAD` that reaches the function costs 0 commands (BRA-38), so it adds nothing to
these figures; which method Vercel sends to revalidate such an entry is not verified. Before BRA-38,
while Vercel did not cache `HEAD`, each one ran the read, 2 commands for the list and 3 for the
stats, without a cap: about 6 `HEAD`s a minute for a month (`6 × 1,440 × 30` ≈ 259K requests, × 2)
used up the 500K plan.

**Before BRA-33**, on Services, per region and month, with the path spellings Vercel does not
normalise (each letter of `reviews` and `stats` plain or `%XX`; their hex codes are digits only, so
the hex case adds nothing, but it does for the `n` of `index` and the `.` of `index.py`):

| Gap                                                                                                                          | Cache keys                  | Worst case a month, per region          |
| ---------------------------------------------------------------------------------------------------------------------------- | --------------------------- | --------------------------------------- |
| encoded path, list (`2⁷` spellings × 2 languages)                                                                            | 256                         | `256 × 96 × 2 × 30` ≈ **1.47M**         |
| encoded path, stats (`2⁵` spellings)                                                                                         | 32                          | `32 × 96 × 3 × 30` ≈ **0.28M**          |
| both encoded-path gaps                                                                                                       | 288                         | ≈ **1.75M**, 3.5 × the plan at 1 region |
| old rewrite shapes (`/api/index`, `/api/index.py`, `/api/reviews?__path=…`, each parameter order, every spelling of `index`) | ≈ 6,000 list, ≈ 1,300 stats | ≈ **46M**                               |

The last row assumes, as observed, that Vercel keys each parameter order separately
(`?lang=ru&__path=reviews` was a `MISS` next to a cached `?__path=reviews&lang=ru`). Either gap
alone used up the 500K plan from one region.

Before BRA-31, `limit` (1–100) made 200 list keys: `200 × 96 × 2 × 30` = **1,152,000** commands a
month per region, more than twice the plan. Before BRA-46 the worst case for both cached endpoints
was **20,160 a month per region**; now it depends on N (table above): 21,120 at N = 50, 24,120 at
200, 40,080 at 1,000, `× R` for `R` regions. On top of the BRA-28 baseline without the cached
endpoints (visits 360K at worst plus 10K for submits and moderation, 370K; 290K realistically), the
500K plan is exhausted at `(500K − 370K) / 21,120` ≈ **6.2 regions** at N = 50 and
`130K / 40,080` ≈ **3.2 regions** at N = 1,000 in the worst case. An attacker who reaches **about
3–6 CDN regions** can therefore use up the plan. How many regions Vercel's CDN caches in, and whether one client can
reach several, is not verified.

**Bandwidth under attack**, list only, per region: `2 × 96 × 30` = 5,760 revalidations a month of
the first pages: ≈ **0.38 GB** at the maximum member size (66 KB over REST since BRA-46; 3.2 GB with
the former 50-member page), plus 30 a month per later page key (≈ 0.66 GB at N = 1,000). At the
maximum size the 10 GB plan is therefore used up at about **24 regions** at N = 50 and **9 regions**
at N = 1,000, after the command budget. Before BRA-31 each window returned `Σ 1..100` = 5,050
members per language: ≈ 314 GB a month per region at the maximum size, ≈ 40 GB realistic.

**Every way to make a distinct URL.** What the function answers, checked in
`tests/transport/test_canonical_query.py`; the `404` and raw-path rows are pinned there for `GET`
and `HEAD` on the ASGI scope itself, so no client library normalises the path first. The last
column is what production showed (BRA-33, `https://brainatlas-ebon.vercel.app`, Vercel Services):

| Variant                            | Example                                                                              | Function answers                                                                                  | Cacheable                               | Production                                                          |
| ---------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- | --------------------------------------- | ------------------------------------------------------------------- |
| canonical                          | `/api/reviews?lang=ru`, `/api/reviews?lang=en`, `/api/stats`, `/api/questions/stats` | `200`                                                                                             | yes: 4                                  | `HIT` on repeats                                                    |
| a later page (BRA-46)              | `/api/reviews?cursor=<signed>&lang=ru`                                               | `200`; forged, tampered or malformed cursor `422`; another order or spelling `308`                | yes: one per signed cursor and language | not yet probed (post-deploy checklist)                              |
| query spelled differently          | `lang=r%75`, `?lang=ru&`, `/api/stats?&`                                             | `308` to canonical (BRA-26)                                                                       | no                                      | never reaches the function: the CDN normalises the query first      |
| path spelled with `%`              | `/api/%72eviews?lang=ru`, `/api/stat%73`, `/api%2Freviews?lang=ru`                   | `308` to canonical (BRA-33)                                                                       | no                                      | was `200 MISS` per spelling; to be checked after the deploy         |
| unknown, removed or repeated param | `x=1`, `limit=5`, `lang=ru&lang=ru`, `__path=reviews`, `__api_path=reviews`          | `422` (BRA-26, BRA-27, BRA-31, BRA-33)                                                            | no                                      | `422` `no-store` (`__path=x`)                                       |
| former function URL                | `/api/index?__path=reviews&lang=ru`, `/api/index.py?__path=stats`                    | `404` (BRA-33)                                                                                    | no                                      | was `200 MISS`; `/api/index?lang=ru` already `404`                  |
| trailing slash                     | `/api/reviews/`, `/api/stats//`                                                      | `404` (`redirect_slashes=False`)                                                                  | no                                      | `404` `no-store`                                                    |
| path case                          | `/api/Reviews`, `/API/stats`                                                         | `404`                                                                                             | no                                      | `/api/Reviews`: app `404`, no Redis; `/API/…`: Next's 404           |
| encoded non-ASCII path             | `/api/%D1%84`, `/api/reviews%D1%84`                                                  | `404`                                                                                             | no                                      | `404` `no-store`                                                    |
| double-encoded letter              | `/api/%2572eviews`                                                                   | `404`                                                                                             | no                                      | not probed                                                          |
| double slash                       | `//api/reviews`, `/api//stats`                                                       | `404`                                                                                             | no                                      | `308` from Vercel to the single-slash URL                           |
| dot segments, raw or encoded       | `/api/./reviews`, `/api/x/../stats`, `/api/%2E/reviews`, `/api/reviews%2E`           | `404` at the function                                                                             | no                                      | raw: resolved by Vercel, `HIT` on the canonical entry; `%2E`: `404` |
| path parameter                     | `/api/reviews;x=1`, `/api/stats%3Bx=1`, `/api/reviews;`                              | `404`                                                                                             | no                                      | not probed                                                          |
| `HEAD`                             | `HEAD /api/reviews?lang=ru`                                                          | as `GET`, empty body; the cached `200` without `Content-Length` and without a store read (BRA-38) | yes, apart from `GET`                   | `HIT` / `STALE` on the cached reads (BRA-45); `MISS` in BRA-33      |
| request headers                    | `Origin`, `Accept-Language`, `Cookie`, `Accept-Encoding`                             | the same answer; no `Vary` header                                                                 | one entry per URL                       | not probed                                                          |

**Verified on Vercel (BRA-33):** the CDN normalises the query before its cache lookup and before
the function (`?lang=ru&`, `?lang=r%75` and `_%5Fpath` share the entry of the plain spelling) but
does **not** normalise percent-encoding in the path; it merges double slashes with a `308` and
resolves raw dot segments; Vercel strips `s-maxage`, so a cacheable answer shows only
`cache-control: public` and the TTL cannot be read from the response; every `404`, `308` and
`422` of the app is `no-store` and `MISS`; a path outside the `/api` rewrite (`/API/…`,
`/%61pi/…`, `/api%2Freviews`) gets Next's static 404 from the cache (`HIT`) without reaching the
function; `/api/index*` is reachable from outside.

**Known gaps:**

- **The later-page bound grows with history (BRA-46).** Every cursor ever issued stays valid, so
  a patient client that walks after many approvals can keep up to N + 1 keys per language hot; at
  N = 1,000 that is 140K a month per region, 2% over the plan together with the 370K baseline.
  Rotating `REVIEW_CURSOR_SECRET` without a previous secret resets it.
- **A leaked `REVIEW_CURSOR_SECRET` reopens the key space**: anyone can sign any position, and the
  cursor pages are back to one Redis read per invented URL. Rotate it as an emergency (see
  "Cursor secret").
- **Late approvals and takedowns (BRA-46).** A review approved late, older than a later page's
  cursor, is missing from that page for up to 2 days; an approved review removed by hand stays on
  its cached page for as long unless the CDN cache is purged by hand (not verified on Hobby).

- **Encoded paths depend on the runtime** (see "What this depends on"): if a deploy shows
  `/api/%72eviews?lang=ru` answering `200`, gap 2 of BRA-33 is open again at ≈ 1.75M a month per
  region.
- **Non-cacheable spellings still work** and are accepted: `POST /api/%72eviews` is accepted as a
  review submission (Turnstile and the rate limit apply as on the canonical path) and
  `GET /api/healt%68` is the health check with `no-store`. Neither creates a cache entry or costs
  more than its canonical URL.

**Accepted (BRA-20), not fixed:**

- **`/API/…` in another case** never reaches the function: the `vercel.json` source `/api/(.*)` does
  not match it, so Next answers its own HTML 404 (from the cache on production), not the error
  envelope. It costs no function call and no Redis command, and it is not a cacheable API answer.
  The function's own `404` for `/api/Reviews` and `/API/stats` is pinned on the ASGI scope.
- **A percent-encoded non-ASCII path** (`/api/%D1%84`) is decoded by uvicorn to a path no route
  has, so every such spelling is a `404` (pinned on the scope, confirmed on production).

**Not verified** (Vercel-only): whether the deployed runtime keeps the `%` in `raw_path` (the
`308` for an encoded path; checked by the post-deploy curls); whether Vercel adds a `Vary` or keeps
one entry per `Accept-Encoding`; how many regions hold their own copy and whether one client can
reach several.

## Visit counter (BRA-8)

`POST /api/visit` → `RecordVisit` → `VisitCounter.record`, one `record_visit` script:

1. `INCR` the address's hour window, `rl:visit-hour:{client}:{n}` (`EXPIRE` when it returns 1, the
   window's first request). The window is **one integer**, `visitors × 2³² + requests` (BRA-28):
   the `INCR` that counts the request also returns the visitors, so no second read is needed.
   `requests` (the value mod 2³²) over `VISIT_REQUEST_LIMIT_PER_HOUR` → refused here, before any
   counting work.
2. `visitors` (the value div 2³²) at `VISIT_VISITOR_LIMIT_PER_HOUR` → refused.
3. `HGET day` from `visits:meta`. If it differs from the request's day, the open day is **folded**:
   its `PFCOUNT` is added to `closed`, its key is deleted, and the request's day becomes the open
   day. This is the only place a day closes: no cron, and a day without visits needs nothing.
4. `PFADD` the visitor to the open day; if it changed, `INCRBY 2³²` adds one visitor to the window.

The packing is exact while every value stays below 2⁵³ (Lua numbers are doubles): both caps are
at most `MAX_VISIT_LIMIT_PER_HOUR` = 1,000,000 (larger values fail at startup), so `visitors` stays
under 2²⁰ and `(10⁶ + 1) × 2³² < 2⁵³`; `requests` would need 4.3 billion requests from one
address in one hour to reach the visitor part. `test_redis_store.py` checks both caps at 10⁶ and a
flood of 2³¹ requests; the same check was run on a real Redis 8.10.

`GET /api/stats` runs `read_visit_stats`: `HMGET day closed`, `PFCOUNT` of the open day;
`today` is that count when the open day is not behind the reader's day, `total = closed + count`.
So `total` is exactly the sum of each day's final estimate, is O(1) to read however old the site is,
and is never below `today`.

- **Clock skew.** A request at most one day behind the open day (another instance's clock just
  before midnight) is counted in the open day; the day never moves backwards for it. A request
  further behind is taken as right and folds the open day, so a single request with a clock in the
  far future cannot freeze the daily reset; the cost is at most one day's visitors counted twice.
- **Rejected: `total += 1` when `PFADD` reports a change.** `PFADD` returns 1 when a register
  changed, not when the element is new: measured on Redis 7, that undercounts by 2% at 1,000
  visitors a day, 17% at 10,000 and 39% at 30,000, so `total` would fall below `today`.
  fakeredis implements a HyperLogLog as an exact set, so no unit test can show it. Also rejected:
  summing every daily key on read (grows forever) and a permanent all-days HLL (an approximation of
  the sum that keeps every visitor's imprint).
- **Rejected for BRA-28:** checking the open day only on an address's first request of the hour
  (one command less on repeats, but it needs a fixed-name open-day HLL and a key-layout migration),
  keeping visitor hashes in function memory (breaks statelessness; its hit rate on Vercel cannot be
  measured) and lower caps (no realistic saving, and a class arriving after the cap is not
  counted).

**Command budget.** Per call, `EVAL` included; asserted in `test_command_costs.py` (old and new
script side by side) and measured with `INFO commandstats` on Redis 8.10:

| Call                                                 | Before BRA-28 |   BRA-28 |
| ---------------------------------------------------- | ------------: | -------: |
| skipped, no address, missing configuration           |             0 |        0 |
| over the request cap                                 |             2 |        2 |
| over the visitor cap                                 |             3 |    **2** |
| repeat visitor                                       |             5 |    **4** |
| new visitor, address already seen this hour          |             6 |    **5** |
| new visitor, the address's first request of the hour |             7 |    **6** |
| the first visit of a UTC day (fold)                  |           + 4 |      + 4 |
| the very first visit (no open day yet)               |           + 1 |      + 1 |
| stats read (one per CDN revalidation)                |             3 |        3 |
| Redis unreachable or over the plan limit             |      1, `503` | 1, `204` |

With 3 pages per visitor (6 + 4 + 4) a page view costs about 4.67 commands (5.67 before); stats
cost at most `96 × 3 = 288` a day per CDN region. The monthly total and the formula are in
"Command budget (BRA-26, BRA-28)".

**Worst case per address.** Once an address has reached the visitor cap, its repeats are refused
too, so the most expensive hour spends its repeats first: `6 + 780 repeats × 4 + 119 new × 5` =
**3,721** commands an hour within both caps (4,621 before; both asserted), and every request over
the request cap costs 2 more. Refusing in Redis can never be free, so a sustained loop from one
address (1 request a second ≈ `3,721 + 2,700 × 2` ≈ 9.1K commands an hour) can still exhaust the
monthly budget in days. The caps bound inflation (at most 120 new visitors per address an hour);
only something in front of the function bounds the budget: the Vercel Firewall rule on `/api/*`
below.

**Rollout and rollback (BRA-28).** The only layout change is the window key: the old
`rl:visit:{client}:{n}` hash is no longer read or written, and the new `rl:visit-hour:{client}:{n}`
string starts empty. No migration step: the old windows expire within the hour. In the deploy
hour each address's caps start again once, so it can get up to twice its caps for that hour. The
day HLL and `visits:meta` are unchanged and shared, so old and new instances running side by side
count the same visitor once (tested with the old script). **Rollback** = redeploy the previous
version; it uses the old key name again, which cannot collide with the new one, and its caps also
start again once.

### Vercel Firewall rate limit on `/api/*` (BRA-28, widened in BRA-45, applied by hand)

Live in production. It is configured in the Vercel dashboard only, so nothing in the repository
creates, changes or tests it.

| Field  | Value                                                                                                |
| ------ | ---------------------------------------------------------------------------------------------------- |
| If     | Request Path **Starts with** `/api/` **AND** Request Path **Does not equal** `/api/telegram/webhook` |
| Then   | Rate Limit, **Fixed Window**                                                                         |
| Window | **600 s** (10 minutes)                                                                               |
| Limit  | **150** requests                                                                                     |
| Key    | **IP**                                                                                               |
| Action | **Too Many Requests (429)** (the default)                                                            |

Per Vercel's docs (checked for BRA-26 and BRA-28): WAF rate limiting is available on Hobby with
**one** rate-limit rule per project within three custom rules, keyed by IP or JA4, fixed windows
of 10 s to 10 min, actions 429 / log / deny (403) / challenge, 1,000,000 allowed requests included,
counters per region; mitigated traffic does not count as CDN requests or data transfer
(https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting,
https://vercel.com/docs/vercel-firewall/vercel-waf/usage-and-pricing). It **cannot live in the
repository**: `vercel.json` → `routes[].mitigate` supports only `deny` and `challenge`, not rate
limiting (https://vercel.com/docs/vercel-firewall/vercel-waf/custom-rules), and `vercel.ts`
documents no firewall property.

- **Why one rule.** Hobby allows only one rate-limit rule, so the BRA-28 rule on `/api/visit` alone
  (also 150 per 600 s) was widened to `/api/`. The number for the visit counter is unchanged, but
  every other API path now spends the same per-address budget.
- **Why the webhook is excluded.** Telegram delivers updates from a few addresses and must never get
  a `429`.
- **What it protects.** Every request the CDN does not answer from its cache invokes the function:
  `308`, `404` and `422` answers, `POST`s and `/api/health` are never cached (`HEAD` on the two
  cached reads now has its own cache entry; `api-contract.md` → "`HEAD` (BRA-38)"). The rule caps
  how often one address can do that, and so the function invocations and CPU spent on the Hobby
  plan, on top of the Redis protections. Requests the CDN does serve from cache spend the budget
  too. One address gets about 900–1,050 requests an hour per region (fixed 10-minute windows need
  not line up with the clock hour), which also caps the Redis spend of its visit calls near
  3.7K–4.0K commands an hour.
- **Why 150.** A page load makes 2–3 API calls (`POST /api/visit`, `GET /api/stats`, and
  `GET /api/reviews` on the home page), so one visitor needs about 50 or more page loads in 10
  minutes to reach it. In-app navigation and returning to the tab can refetch the stats or the list
  once they are older than 60 s, and those calls count too.
- **Shared addresses.** A school, an office or a shared Wi-Fi network has one budget. 30 people
  behind one address have 5 requests each per 10 minutes: all of them opening the home page at once
  (about 90 requests) passes, all of them browsing several pages in the same window does not.
- **What a limited visitor sees.** The pages still load, because the rule matches only `/api/`. The
  visit is not counted, the footer and the reviews list cannot refresh, and a review submission
  fails with the site's general "unavailable" message: the firewall's answer is plain text with
  `x-vercel-mitigated: deny` and no `Retry-After`, not the API's `429 rate_limited` envelope.
- **What it does not cover.** `/api` without a trailing slash does not start with `/api/`, and
  `vercel.json` still sends it to the function (`404`). `/api/telegram/webhook` is excluded by
  design: a request with a wrong secret costs no Redis command but is still an invocation. Neither
  is capped.

**Verified on production (BRA-45):** 170 `GET /api/health` from one address gave 150 × `200` and
20 × `429`, and the window reset after 10 minutes.

**Not verified:** that Telegram's path stays unlimited under load, whether blocked requests count as
function invocations, and what happens past the 1,000,000 included requests on Hobby.

**Operations.**

- The rule belongs to the Vercel project: a new project or environment needs it recreated by hand.
  1. Open the project → **Firewall** → **Configure** → **+ New Rule** (on the existing project, edit
     the rule: there is no room for a second rate-limit rule).
  2. **If**: Request Path, Starts with, `/api/`. Add an **AND** condition: Request Path, Does not
     equal, `/api/telegram/webhook`.
  3. **Then**: Rate Limit. Accept the pricing dialog the first time (**Continue**).
  4. **Fixed Window**, Time Window `600` s, Request Limit `150`, counting key **IP**.
  5. Action **Too Many Requests (429)**, then **Save Rule**.
  6. **Review Changes** → **Publish**.
  7. Check: 170 quick `curl https://<production host>/api/health` from one machine end in `429`.
     That machine stays limited on every `/api/` path until the window ends.
- Every change needs **Review Changes** → **Publish**; a saved rule that is not published does
  nothing.
- **Tightening later.** Once the once-a-day browser flag (BRA-25, below) ships, visit calls almost
  disappear and the limit can be lowered, for example to **30 per 600 s**, the value planned while
  the rule covered `/api/visit` only. It now also counts stats, reviews and everything else under
  `/api/`: a class of 30 opening the home page would send about 90 requests even with the flag, so
  redo that arithmetic before choosing the number.

### Optional follow-up: a once-a-day flag in the browser

**Pending a team decision on the no-cookies rule.** The flag is not a cookie and is never sent to
the server, but it is something stored on the visitor's device for counting, which the locked
"No cookies, ever" decision may be read to exclude. Not part of BRA-28; for the frontend (BRA-25)
if the team agrees:

1. Before calling, read `localStorage` key `neuroctivity-visit-day` (a plain `YYYY-MM-DD`
   string; registered in `src/shared/config` like the other storage keys).
2. If it equals today's UTC date (`new Date().toISOString().slice(0, 10)`), do not call.
   Otherwise `fetch('/api/visit', { method: 'POST', keepalive: true })` with no body.
3. Write today's date **only after a `204` that really counted the visit.** A `204` does not prove
   that: the API also answers `204` for a skipped request and, fail-open, while Redis is
   unreachable or over the plan limit (see "Behaviour at the plan limit"). So a flagged browser can
   lose that day's count during an outage; the API has no way to tell the browser the difference
   without a contract change. Any other answer or a network error: no write, try again on the next
   page.
4. If `localStorage` throws (private mode, storage disabled), call on every page, as without the
   flag. Never send the value anywhere.

Effect: one call per browser per UTC day, so a page view costs about `6 / p` = 2 commands instead
of 4.67 (visits ≈ 120K a month instead of 280K). Counting: unique visitors per day and the total
are unchanged; a browser whose clock is wrong can miss one count around midnight UTC. Without the
flag, the backend behaves as described above.

## Questions for the psychologist (BRA-58)

`POST /api/questions` → `SubmitQuestion`, `GET /api/questions/stats` → `ReadQuestionStats`
(`application/questions.py`). The question goes straight to the group in `TELEGRAM_MODERATION_CHAT_ID`
and nothing of it is stored. There is no moderation, no translation and no button.

**Order.** Each step runs only if the one before it succeeded:

1. The rules (`domain/question.py`): `validated_text` and `validated_name` of a review, except that a
   name with nothing visible is `None`, an anonymous question, and the optional contact (BRA-62, below).
2. `verify_human` (`application/human_check.py`, shared with reviews): Turnstile, then the single-use
   claim of the token.
3. `acquire_windows` takes one slot of the hourly cap. Over it → `429` and one
   `question_rate_limited` warning.
4. `sendMessage`, once. The server never retries it.
5. `count_question` increments `questions:total`, then `202`.

**When a step fails.**

- **Telegram** (a refusal, its own `429`, a bad answer, a network error, the 3 s timeout): the slot is
  given back with `release_windows`, nothing is counted, `503`. It logs `telegram_call_failed` with the
  cause and `service_unavailable` with `dependency: telegram`.
- **The release**: still the Telegram `503`, plus one `question_slot_not_released` warning. The slot
  stays taken until the hour ends. The same happens if the function is killed during the send, or if
  Redis took the slot but its answer was lost: giving back a slot that may not be ours could let the
  cap be exceeded.
- **The increment**, for any Redis failure: the visitor still gets `202`, plus one
  `question_not_counted` warning with `operation` and `error`. It is not retried, so the total can miss
  a question but never counts one twice. An operator can correct it with `INCRBY`.
- **Redis before the send**: `503`, nothing is sent. Questions fail closed, like reviews.

**No double send.** The token is claimed before the send, so replaying a request is `403`. One case
remains and is accepted: Telegram accepted the message but its answer was lost or late, the visitor
sees `503`, and a retry with a new token posts it again. The Bot API has no idempotency key, and even a
hash of the question would be stored visitor data.

**Why the slot is taken before the send.** Counting after it would let concurrent questions pass the
cap together. Taking it first and giving it back keeps the cap exact under concurrency, and a failed
delivery does not spend it.

**The cap is global** (`QUESTION_GLOBAL_LIMIT_PER_HOUR`, default 60), by the customer's decision; no
address is read or hashed, so questions do not need `CLIENT_HASH_SECRET`. The upper bound, 1,200, is
what Telegram lets a bot post to one group (20 messages a minute,
https://core.telegram.org/bots/faq). What it leaves open:

- **Anyone can use it up.** 60 accepted questions from one person close the form for everybody until
  the hour ends. Turnstile stops simple scripts, not a person or a paid solving service.
- The windows are fixed clock hours, so up to twice the cap can arrive around the turn of an hour.
- The group gets at most 1,440 questions a day, and the total grows by no more than that. A spam message
  counts like any other; only a manual correction removes it.
- A burst of 60 within a minute is over Telegram's 20 a minute. Questions beyond that are `503`, and
  **a review card sent in that minute can fail too**; `/pending` re-sends it.
- **The cap does not protect the Redis budget.** A refused question still costs 4 commands. One address
  at the firewall's limit (≈ 900 an hour) with a valid token each time is `60 × 7 + 840 × 4` = 3,780 an
  hour, ≈ 91K a day: the whole plan in about 5–6 days.
- **Emergency stop without a deploy:** a Vercel Firewall custom rule that denies Request Path _Equals_
  `/api/questions`. The stats keep working. Hobby has three custom rules, one of them already used.

**The contact** (BRA-62, `optional_contact`) is a Telegram handle or an email address; the formats and
reasons are in [`api-contract.md`](api-contract.md).

- `contact_violation` holds the whole rule and the order is part of it: the 254 cap, the ASCII guard, the
  two formats, the link check, `invalid`. The cap comes first so that no pattern ever sees a longer value. The
  formats come before `contains_link`, which flags every email address. The transport calls the same
  function, so the two layers cannot disagree.
- The patterns are ASCII classes used with `fullmatch`, never `\w` or `$`, and no repeated group can
  match the same characters in two ways, so they cannot backtrack catastrophically. Keep both
  properties when changing them.
- It reuses `normalize_author_name`. Do not add NFKC: it would turn look-alikes into a valid address that
  the visitor did not type. NFC, which the shared rules apply, does this for three code points (the Kelvin
  sign becomes `K`), so `normalize_contact` first replaces any such character with U+FFFD; the ASCII guard
  then refuses the value. An `isascii()` check alone, run after normalization, would not see them.
- **It is personal data and lives only in the request and in the Telegram message.** Never store it,
  hash it, log it, count by it or put it in an exception; `ReviewRuleError` carries the field and the
  reason only. `tests/test_log_privacy.py` fails if it reaches a log record or an answer.

**The message** (`question_text`) is plain text with no `parse_mode`, no `reply_markup` and previews off.
The two contact lines are there only when a contact was given:

```
Вопрос психологу
Имя:
│ Анна
Контакт:
│ @anna_k

Как справиться с тревогой?
```

- It reuses `name_lines` of the review card, so the BRA-51 rule holds: a normalized name is one line,
  alone after `│ `. An anonymous question shows `│ Аноним`. A visitor who types `Аноним` looks the same;
  accepted, because it means the same.
- The first line is always the header, and the text starts after the first blank line. The text may hold
  lines that look like a header or a review card; they are always below the real header, in one message
  without buttons. Prefixing every line was rejected: it makes a question hard to read and copy.
- The longest message is 2,392 UTF-16 units of Telegram's 4,096 (2,126 without a contact).
- **Telegram finds mentions and emails in plain text by itself** and makes them tappable. For the contact
  this is wanted and left alone: the format is validated strictly, so nothing but one handle or one
  address can be there, and the team can reply with a tap. Auto-links in names and texts, which are
  free text, are a separate question (BRA-56).

**Configuration.** Questions need storage, `TURNSTILE_SECRET_KEY`, `TELEGRAM_BOT_TOKEN` and
`TELEGRAM_MODERATION_CHAT_ID`; the webhook secret and the moderator list are not needed. Anything
missing is named once at startup (`question_configuration_missing`) and only `POST /api/questions` is
`503`; the stats need storage only. `REDIS_KEY_PREFIX` keeps the totals of two environments apart.

**Timeouts.** Turnstile 3 s, each Redis call 2 s, Telegram 3 s. The worst successful path is about
12 s (3 + 2 + 2 + 3 + 2), the same as a review. The 3 s values are `httpx` timeouts per phase
(connect, read, write), not totals.

**Not verified until production:** a real message in the group, the CDN caching of the stats, and the
firewall counting the new paths (its rule matches every path under `/api/`, so no change is needed).

## Behaviour at the plan limit (BRA-28)

When Upstash is over the free plan, every command fails with `ERR max requests limit exceeded`
(https://upstash.com/docs/redis/troubleshooting/max_requests_limit). The docs do not say whether
the failed commands are billed or when the limit resets. Each endpoint then:

| Endpoint                               | Answer                                                                                                                     | Logged once as                                |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------- |
| `POST /api/visit`                      | **`204`, not counted** (fail-open); one call, no retry. The same for a transport error or the 2 s timeout.                 | `visit_not_recorded`                          |
| `GET /api/reviews`                     | the CDN keeps serving the last list (`stale-if-error=604800`); with no cached entry, `503 service_unavailable`, `no-store` | `service_unavailable`, `list_approved`        |
| `GET /api/stats`                       | the CDN keeps serving the last numbers (`stale-if-error=86400`); with no cached entry, `503`, `no-store`                   | `service_unavailable`, `read_visit_stats`     |
| `POST /api/reviews`                    | `503` after Turnstile (fails closed)                                                                                       | `service_unavailable`, `claim_token`          |
| `POST /api/questions`                  | `503` after Turnstile (fails closed), nothing is sent                                                                      | `service_unavailable`, `claim_token`          |
| `GET /api/questions/stats`             | as `GET /api/stats`                                                                                                        | `service_unavailable`, `read_question_count`  |
| Telegram webhook                       | `200`; the moderator is told to try again                                                                                  | `moderation_store_unavailable`, `claim_token` |
| `GET /api/health`, `/api/openapi.json` | unaffected (no Redis)                                                                                                      | nothing                                       |

The name after the event is the line's `operation` (the script that failed).

**When Turnstile cannot answer** (BRA-35), `POST /api/reviews` and `POST /api/questions` are `503` before any Redis command and
writes one `service_unavailable` line with `dependency: human_check`, `operation: siteverify` and:

| Failure                                  | `reason`           | Also in the line                   |
| ---------------------------------------- | ------------------ | ---------------------------------- |
| timeout (3 s) or network error           | `transport_error`  | `error`: the exception type        |
| a status other than `200`                | `http_status`      | `detail`: the status               |
| an answer that does not match the schema | `malformed_answer` | `error`: `ValidationError`         |
| a configuration or provider error code   | `provider_error`   | `detail`: the codes, 64 characters |

A token the provider rejects is not an outage: `403`, logged at `info` as `turnstile_rejected`.

The counter fails open because it is a vanity number the site never waits for, and failing open
writes nothing, so it is not a way around a limit. It fails open **only** when the store is
unreachable (see "Redis: client, keys and scripts"): missing configuration and an unusable client
address stay `503`, any other Redis error reply or an answer of the wrong shape stays `503`, and
any other exception stays `500`, so a bug is never hidden as a `204`. A stale list is the true list,
because no approval can happen while Redis fails. Vercel documents `stale-if-error` for Functions
and names a 500 as an example of an error; that it also covers a 503 is **not verified**.

**Upgrade path: a decision for the team, no code change.** Upstash pay-as-you-go
(https://upstash.com/pricing/redis, https://upstash.com/docs/redis/overall/billing):

- $0.20 per 100K commands, and **no free allowance once upgraded** (the 500K are free only on the
  free plan): the realistic ≈ 305K a month would cost about $0.61, the worst case ≈ 390K about
  $0.78. Storage is billed too; there is no free storage on paid plans.
- Bandwidth free up to 200 GB a month, then $0.03 per GB.
- A **monthly budget** per database: when it is reached the database is rate-limited instead of
  billing more, which brings back the behaviour above at a level the team chose.
- Upgrading keeps the data, with about 1–2 s of downtime while clients reconnect
  (https://upstash.com/docs/redis/howto/upgrade-database); whether the URL and token stay the same
  is not stated, so check `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` in Vercel after
  upgrading. Previews share the database and its bill.

## Logging (BRA-22)

Configured once, in `create_app`, before the wiring writes its startup warnings
(`infrastructure/logs.py` → `configure_logging`). Standard library only.

- **Scope.** One handler on the `neuroctivity` logger, level from `LOG_LEVEL`. The root logger and
  third-party loggers keep Python's defaults (`httpx` and `httpcore` stay raised to WARNING, because
  their INFO lines carry the bot token in the URL). The package logger still propagates, so
  pytest's `caplog` sees every record, and nothing is printed twice under uvicorn.
- **Default `warning`.** Before BRA-22 Python's last-resort handler printed warnings only, as the
  bare event name. The default keeps that volume and adds the detail fields. `info` adds one line
  per submit, decision, skipped visit and ignored update; use it to debug, not as a standing
  setting.
- **Format: one JSON object per line**, ASCII only (`json.dumps` escapes everything else, so a
  value can never break a line):
  `{"level": "warning", "logger": "neuroctivity.application.visits", "event": "visit_not_recorded", "operation": "record_visit", "error": "ReadTimeout"}`.
  WARNING and above go to stderr, the rest to stdout; the stream is looked up per line. Vercel
  adds its own timestamp and request id.
- **The event is the message template** (`record.msg`), never the interpolated message, so an
  argument passed with `%s` is not written. Log a fixed snake_case event name and put the detail in
  `extra`.
- **Only listed fields are written.** `LOGGED_FIELDS` in `infrastructure/logs.py` is the allowlist;
  any other `extra` key is dropped. `tests/infrastructure/test_logs.py` reads every `extra=` in
  `src` (dict literals, spreads, `**kwargs` passed through, `error.log_fields`) and fails when a
  key is logged but not listed, or listed but never logged. A new field is a conscious change: it
  goes into the list in the same change, and it must hold an id, a name, a type, a count or a
  fixed reason, never visitor data.
- **Exceptions** are written as their type (`exception`) and their stack frames (`traceback`),
  never `str(exception)`; `unhandled_error` also carries the type in `error`. `RedactedError` stays
  in the middleware for any other handler that prints messages.
- **Never logged:** secrets and tokens (Turnstile, Telegram, Upstash, the webhook secret, the
  client hash secret), client hashes, IP addresses or address groups, `User-Agent`s, review text,
  the text, name or contact of a question, translations, moderator messages, Telegram error
  descriptions, Redis or provider replies and exception messages. `tests/test_log_privacy.py` drives the real handler (outage on a visit, any
  other Redis failure, a failed submit, a Turnstile outage, damaged records in a listing and on
  lookup, removed orphan ids, an unhandled error, moderation) and asserts none of them reaches
  stdout or stderr, raw or JSON-escaped.
- **One line per failure.** A dependency failure is raised with what the log needs and written by
  whoever handles it, never where it is raised: `visit_not_recorded` (the fail-open visit),
  `service_unavailable` (any endpoint's `503`, with `dependency`),
  `question_not_counted` and `question_slot_not_released` (BRA-58), or
  `moderation_store_unavailable` (the webhook, with `update_id`). The fields travel in the error's
  `log_fields`: a Redis failure carries `operation` (the script) and `error` (the exception type);
  a Turnstile outage adds `reason` and `detail` (see the plan-limit section); a damaged review
  found on lookup adds `reason: review_record_malformed` and `review_id` (BRA-35). An answer of the
  wrong shape carries `operation` and `error` like any other Redis failure (BRA-37). The former
  `redis_unavailable`, `turnstile_unavailable`, `review_record_malformed` and
  `review_listing_malformed` events are retired:
  search for `operation`, `dependency` or `reason` instead. During an outage at 2,000 page views a
  day this halves the visit lines, about 4,000 → 2,000 a day. Nothing is throttled or de-duplicated
  in the function: it keeps no state between requests.

**Not verified** (needs a preview deploy): that each line appears in Vercel's runtime logs with its
fields, and which level Vercel shows for stdout and stderr.

## Statelessness

- Functions keep no state between requests. Everything that must survive lives in Redis.
- Any instance can serve any request; cold starts are normal.
- Keep imports light in the entrypoint: everything imported at module level is paid on every cold
  start.

## Testing

[`testing.md`](testing.md) is the full approach. The summary:

- **Domain:** pure unit tests — the state machine, the review invariants, the visitor hash.
- **Application:** against fake ports, including every failure mode and malformed provider
  output.
- **Transport:** every route's statuses and bodies, including every error code, checked against
  the generated schema.
- **Adapters:** a thin, separate integration suite against real providers, not in the fast suite.

## CI enforcement

The backend is gated by three jobs in `.github/workflows/ci.yml`: `backend`, `backend-audit` and
`secrets`. Every point runs through a `make` target in `apps/backend`, so a failure reproduces
locally with the same command CI uses.

No linter verifies SOLID. What CI can enforce are the measurable proxies that make violations
expensive and visible; review still checks the principles themselves.

| #   | Point                | Enforced by                                                     | CI job / `make` target      |
| --- | -------------------- | --------------------------------------------------------------- | --------------------------- |
| 1   | Formatter            | `ruff format --check`                                           | `backend` / `check`         |
| 2   | Linter               | `ruff check` with `select = ["ALL"]`, any finding fails         | `backend` / `check`         |
| 3   | Types                | `mypy` strict plus `disallow_any_explicit`; suppression guard   | `backend` / `check`         |
| 4   | Layering             | import-linter, three contracts in `pyproject.toml`              | `backend` / `check`         |
| 4a  | Contract drift       | `openapi_export --check` against `.claude/backend/openapi.json` | `backend` / `check`         |
| 5   | Complexity budget    | ruff `C901`, `PLR0913`, `PLR0915`, `PLR1702`                    | `backend` / `check`         |
| 6   | Dead code            | `vulture` over `src`                                            | `backend` / `check`         |
| 7   | Tests                | pytest, including the transport tests                           | `backend` / `test`          |
| 8   | Coverage floors      | `coverage report --fail-under`                                  | `backend` / `coverage-gate` |
| 9   | Dependency + secrets | `pip-audit` over `uv.lock`; `gitleaks` over the full history    | `backend-audit`, `secrets`  |

1. **Formatter check** — no debate about style in review.
2. **Linter, warnings are errors** — every ruff finding fails the build. The only rule families
   switched off are `D` (docstrings: the repo carries no comments), `CPY` (copyright headers) and
   the two that conflict with the formatter (`COM812`, `ISC001`). Tests additionally allow
   `assert`, magic values and seeded pseudo-random generators (`S311`, for reproducible property
   tests); `api/*.py` allows `INP001`, because an `__init__.py` in `api/` would
   itself become a function.
3. **Static types** — mypy `strict`, `disallow_any_explicit`, `disallow_any_unimported`, with the
   pydantic plugin. `make guard` fails on any `# type: ignore`, `# mypy: ignore-errors`, `# noqa`,
   `# ruff: noqa` or `# pragma: no cover` under `src`, `tests` and `api`: the repo
   allows no comments, so a justification for a suppression cannot exist.
4. **Layering** — three import-linter contracts: the layer order (`openapi_export` |
   `telegram_webhook` → `main` → `wiring` → `config` → `transport` | `infrastructure` →
   `application` → `domain`), domain and application free of HTTP and settings packages
   (`fastapi`, `starlette`, `uvicorn`, `httpx`, `httpx2`, `pydantic_settings`, the Redis clients),
   and a pure domain (no clock, randomness, serialisation, schema or I/O modules). Telegram is
   called with `httpx` behind the `ModeratorChat` port, so there is no Telegram SDK to forbid; if
   one is ever added, it goes on the forbidden lists in the same change.
5. **Complexity budget** — mirrors the frontend's (`eslint.config.ts`):

   | Limit                 | Frontend | Backend         | Rule      |
   | --------------------- | -------- | --------------- | --------- |
   | Cyclomatic complexity | 12       | 12              | `C901`    |
   | Parameters            | 4        | 4               | `PLR0913` |
   | Nesting depth         | 4        | 4 nested blocks | `PLR1702` |
   | Function size         | 80 lines | 40 statements   | `PLR0915` |

   Function size is counted in statements on the backend because a line count would reward or
   punish formatter wrapping. `PLR1702` is a preview rule, enabled explicitly with
   `explicit-preview-rules`.

6. **Dead code** — `F401`, `F811`, `F841` (via `ALL`) and `vulture` at 60% confidence over
   `src`. Framework wiring is listed in `[tool.vulture]` rather than hidden: route
   handlers (`@router.*`), `model_config` and the `create_app` factory. `ignore_names` is global,
   so a new name goes there only when a framework calls it by name and it cannot be made visible
   by passing it through a constant. Schema fields and enum members that only Pydantic reads are
   named one by one in `apps/backend/vulture_whitelist.py`; a new model field is added there. So
   is `UpstashEvaluate.aclose`, which production never calls (the client lives as long as the
   function) and only the live test and its unit test use.
7. **Tests** — `make test` runs the whole suite with branch coverage.
8. **Coverage floors** — `make coverage-gate`:

   | Scope                                    | Floor |
   | ---------------------------------------- | ----- |
   | Whole package                            | 95%   |
   | `domain` + `application`                 | 98%   |
   | `infrastructure`, `transport`, `main.py` | 90%   |

   Coverage is a floor, not a goal; do not chase 100%.

9. **Security** — `make audit` exports `uv.lock` with hashes and runs `pip-audit` (version pinned
   in the Makefile). The `secrets` job runs `gitleaks` (version and sha256 pinned in the workflow)
   over the full history with `.gitleaks.toml`, which extends the default rules with no allowlist.

### What stays in review, not CI

- Does each unit have one reason to change, or is a "god service" forming? (S)
- Does a new language or moderation action extend a registry, or edit a shared switch? (O)
- Do fakes and real adapters honour the same contract — same errors, same timeouts? (L)
- Are ports shaped by what the application needs, not by the provider SDK? (I)
- Is anything constructing a client or opening a connection inside domain or application code? (D)
- Could anything here store or log a raw IP, a token or a secret?
