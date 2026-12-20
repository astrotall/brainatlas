# Backend testing guide

How to test the API in `apps/backend/`. It prescribes _what_ to test and _what not to_; the runner is
pytest with coverage, run through `make test` and `make coverage-gate`.

## The one principle: test the boundaries, not the happy path

The happy path is the least likely place a bug hides and the most likely thing to be exercised by
hand anyway. A suite that is mostly happy-path assertions is green and useless.

So write **one** happy-path case per behaviour, as an anchor that documents intent, and spend the
rest of the budget where bugs actually live:

- **boundaries** — min, max, one below min, one above max, empty, zero, off-by-one;
- **failure modes** — what Redis, Turnstile, Telegram and the network do _wrong_;
- **invariants** — the things that must never be true, regardless of input;
- **state transitions** — the illegal ones, not just the legal ones;
- **idempotency and concurrency** — the same request twice, the same webhook update twice.

If a test would still pass when you delete a random branch of the code, it is testing the happy
path. Delete it or point it at a boundary.

## What each layer tests

Mirrors the layers in [`engineering-guide.md`](engineering-guide.md). Dependencies point inward,
so tests get cheaper and more valuable the further in you go.

| Layer           | Kind                    | Runs               | Focus                                                                         |
| --------------- | ----------------------- | ------------------ | ----------------------------------------------------------------------------- |
| **Domain**      | Pure unit, no I/O       | Every commit, ms   | Review invariants, the status state machine, the visitor-hash rules.          |
| **Application** | Unit against fake ports | Every commit       | Orchestration under success **and** every failure mode. No network.           |
| **Adapters**    | Integration             | Separately, rarely | The seam with real Upstash, Turnstile and Telegram. Not in the fast suite.    |
| **Transport**   | Contract tests          | Every commit       | Every status and body matches the committed `openapi.json`; every error code. |

Contract tests read `.claude/backend/openapi.json` through `apps/backend/tests/transport/openapi.py`:
`assert_documented` checks that a response's status is declared for the operation and that its
body validates against the declared schema; `assert_error` checks the envelope, `no-store` and
`nosniff`; `field_reasons` returns the `(field, reason)` pairs of a `422`. Assert on `code` and
`reason`, never on `message`. A test that freezes the schema itself checks the published limits
(`minimum`, `maxLength`, `enum`), because the frontend reads them from there.

Adapters are exercised in two ways. The Lua scripts run in `fakeredis` (with `lupa`), and the
Redis adapters and the in-memory adapters share **one contract suite**
(`tests/infrastructure/test_storage_contract.py`, parametrized over both), so a fake can never
drift from the real thing. The Turnstile and Telegram adapters (and the `telegram_webhook` CLI)
run against `httpx.MockTransport`; Telegram has no live test, the manual end-to-end script in the
BRA-7 report covers it. The only test
that talks to a real provider is `tests/integration/test_upstash_live.py`, marked `integration`,
deselected by default and skipped unless `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN`
are set; run it with `make test-integration` against a non-production database. It writes under a
random prefix and deletes its keys in a `finally`. Every Upstash client it opens is closed inside
the same `asyncio.run` (`UpstashEvaluate.aclose()`, `async with Redis(...)`): an unclosed one
leaves its socket open, and `filterwarnings = ["error"]` turns that `ResourceWarning` into a
failed run. Do not filter the warning; close the client. Tests added since BRA-26 write under
`dev:it-<random>`, so a real database only ever sees `dev` keys from them.

Command cost is tested, not estimated: `CountingRedisRunner` (`tests/redis_runner.py`) wraps each
script so fakeredis counts its `redis.call`s, and `tests/infrastructure/test_command_costs.py`
asserts every row of the budget in [`engineering-guide.md`](engineering-guide.md) → "Command
budget". The pre-BRA-26 scripts are kept verbatim in `tests/legacy_scripts.py`, so the "before"
column is measured too and the coexistence tests run the real old code. A change that moves a cost
updates the test and the table together.

Shared helpers: `tests/fakes.py` (`Harness` wires the use cases to in-memory adapters with a fixed
clock, sequential ids and a stub human check; `ModerationHarness` wires `Moderate` to the memory
store, a `FakeChat` that records every call and can fail any of them, and a `FakeStopwatch`),
`tests/logs.py` (`logged_text` includes the
`extra` fields, which `caplog.text` does not, so privacy assertions see everything that was
logged).

The bulk of the suite is domain + application. Adapters get a thin integration layer, not
exhaustive coverage — you are not testing the provider's SDK.

## The boundaries that matter for this API

This is the checklist. These are the cases worth writing; the happy path is assumed.

### Request validation (reviews)

- `rating` at 0 (reject), 1 (accept), 5 (accept), 6 (reject), `"5"` as a string, `5.0`, `5.5`,
  `true`, `1e400`, `NaN`.
- Text at the minimum length − 1, the minimum, the maximum, the maximum + 1 — after
  normalization, counted in code points (an astral emoji is one). Whitespace-only text is empty,
  and so is text of only Hangul fillers or Braille blanks, or of combining marks with no base
  (`too_short`); `x`×9 + a filler is `too_short`, and so are a mark + 9 letters (also after a
  space), 50 non-characters and `x`×9 + U+E0FFF; a mark + 10 letters is accepted.
- A link in the text (`http://`, `https://`, `www.`, a bare domain) is rejected.
- `lang` outside `ru` / `en` is rejected.
- Unknown or extra fields are rejected; so is an unknown or repeated query parameter.
- A body over 16 KiB, a body that is not JSON, a non-JSON content type and an absent body each
  yield `422 validation_failed` with a `body` field, never a 500.
- Strict JSON (BRA-20, `tests/transport/test_request_parsing.py`): UTF-16 / UTF-32 in every byte
  order, a UTF-8 BOM (also doubled), Latin-1 and CP1251 bodies, and a repeated key (different or
  equal values, spelled with an escape, the last field, an unknown field, nested, inside an array)
  are each `422` on `body` with no Turnstile call and nothing stored; a BOM inside a string value
  and keys that differ only in case are not refused; the visit counter still ignores its body.
- An oversized body on an unknown path is `404`, with a wrong method `405` with the exact `Allow`;
  on a known route it is still `422 too_long`. `LimitBodySize` hands an unrouted request on without
  reading the body.
- Echoed unknown names (query and body): each unprintable class (C0, DEL, C1, bidi, zero-width,
  BOM, line and paragraph separators, private use, no-break space, tag characters) becomes U+FFFD;
  Cyrillic, emoji and the space are kept; the name is still cut to 64 (cutting before or after the
  replacement is the same, one code point for one); a lone surrogate is never a `500`; a seeded
  sweep of random code points only ever echoes printable names.
- Parser limits: 8,000 nested arrays, an integer past Python's digit limit, `NaN` / `Infinity` and a
  UTF-16 body declared with `charset=utf-16` are each a `422`, never a `500`; a reserved parameter or a
  percent-encoded path on `/api/reviews` keeps its size limit.
- **Mutation checks for BRA-20** (run by hand, every one must turn a test red): the strict route
  not installed; repeated keys allowed; no `object_pairs_hook`; decoding with `errors="replace"`
  or as `utf-8-sig`; `json.loads` on the bytes; the route check always true, always false, or
  accepting a partial (method) match; names not sanitised, sanitised but not cut, only ASCII
  controls replaced, whitespace kept, non-ASCII replaced too, unprintable characters dropped
  instead of replaced. Cutting before or after the replacement is an equivalent mutant.
- No validation error echoes the submitted value.
- Bad input yields `422 validation_failed` in the documented error envelope, never a 500.

### Author name (BRA-40, required since BRA-42)

- **Validation** (`tests/domain/test_review.py`, `tests/transport/test_reviews_contract.py`):
  omitted, `null`, `""`, spaces, NBSP, narrow NBSP, ideographic space, zero-width space or joiner,
  BOM, an RLO alone, a lone surrogate (sent as a JSON escape), each Hangul filler (U+3164, U+FFA0,
  U+115F, U+1160) and the Braille blank (U+2800) alone or 60 of them, an RLM before a filler, a
  lone combining mark, 30 marks, a lone VS16, two marks around a joiner, a lone non-character,
  60 × U+10FFFF, U+2065 / U+FFF0 / U+E0000 between spaces, a non-character between two marks,
  and non-characters sent as JSON escapes or raw UTF-8 → `422` with exactly
  `[("name", "required")]`, an omitted key included (never `missing`), in the domain
  `RuleViolation.REQUIRED`; a blank name never reaches Turnstile, the rate limiter, the store or
  the notifier, and a domain `REQUIRED` raised after the schema is still `422 required`; line breaks
  (`\r\n`, U+2028, U+0085), tabs and runs of spaces → one space; bidi controls (LRM, RLM, RLO,
  isolates, ALM), NUL and other controls removed; NFC (`e` + U+0301 → `é`); at most 4 combining
  marks in a row; `👩‍🔬` and `❤️` kept; Hebrew, Arabic and mixed-direction names, `|`, `:`, a
  name that looks like a member, HTML and `J.R.R. Tolkien` kept as written. Length in code points:
  50 ASCII and 50 four-byte emoji accepted, 51 of either `too_long`, also when the 51st code point
  is a combining mark NFC cannot compose or comes from a collapsed line break; a leading mark
  before 50 letters is accepted as 50 (also after a space), before 51 it is `too_long`; 50
  letters with 10 non-characters are accepted, 51 with one `too_long`. Links
  (`site.com`, `t.me/…`, `www.`, `https://`, an e-mail) → `links_not_allowed`. A number, a boolean,
  an array or an object → `invalid`. `Name` → `unknown_field`, a repeated `name` key → `body`
  invalid. A bad or blank name is reported together with a bad rating and text
  (`[rating, text, name]`, an omitted name too), never hides them or is hidden by them; the domain
  reports a bad text before a blank name. No
  error body contains the name. A bad name never reaches Turnstile, the rate limiter or the store.
- **Normalization sweep:** see "Normalization (BRA-43, BRA-44, BRA-50, BRA-51)" below; the name sweep runs one
  pass only, and a second validation of its result leaves it unchanged.
- **Contract:** the request `name` is `string(1..50)`, in `required`, no `anyOf`, no `default`;
  `FieldReason` ends with `required`; the listed `name` is `string(1..50)`, not required, never
  nullable; an item without a name has no `name` key; the name is the same in both list languages
  and for both original languages. A legacy review stored without a name (simulated in
  `test_reviews_flow.py`) stays listed in both languages, without the key, next to a named one.
- **Storage** (`test_published_reviews.py`, `test_storage_contract.py`, both backends): a name
  survives lookup, `/pending`, approve and the list unchanged; a hash without a name holds exactly
  the legacy fields; reject leaves only `status` and `created_at`; every member layout of the
  compatibility table in the engineering guide parses (legacy 8 fields, 9 with an empty slot, 9
  with a name), any other count is damaged, a name over 50 is damaged; the Lua builder round-trips
  edge names (4-byte maximum, separators, RTL, joiners); the 400 generated reviews carry names; the
  first read migrates named legacy reviews; the healing approve restores names of reviews approved
  by old code; a projection built by the previous version (8-field members) is read without names
  and a `DEL` brings them back; a review approved by an in-flight previous version misses its name
  until the `DEL`.
- **Cost** (`test_command_costs.py`): a name adds no command to submit (4), approve (8), list (2)
  or the rebuild (`n + 4 + 1`); reject is 11.
- **Card and privacy:** the name is plain text with no `parse_mode`, under an `Имя:` label and
  alone on the next line after `│ `, directly before the language line (BRA-51): the line is
  exactly `│ ` + the name for `Анна`, `«Анна»`, `не указано»`, `Анна» Язык: английский «x`, a
  fake `Получен:` line, `Язык: английский` itself, `│ Анна`, a Hebrew name, a filler and a stored
  leading mark, the card keeps exactly one `Язык:` and one `Получен:` line, both below it, and
  nothing in the name is escaped or replaced; a visitor who typed `не указано` gets
  `│ не указано` and never the one-line form; `Имя: не указано` on one line only for a legacy
  review stored without one; kept on the awaiting card and the approved verdict,
  never on a rejected or a review-less verdict; the help says it is published untranslated; the
  longest card (1,000 + 50 four-byte characters, awaiting) fits 4,096 UTF-16 units. No log line,
  on a failed submit, a damaged hash or member, or a full moderation round, contains the name.
- **Mutation checks for BRA-40** (run by hand; all 30 turned a test red): parser reading only 9
  fields or any count; `create_review` writing `name=""` or dropping it (in Lua or in Python);
  `name` left out of `MEMBER_FIELDS`, placed before `created_at`, or out of `CONTENT_FIELDS`; a
  second `HSET`; `publish()` dropping the name or tying it to the language; whitespace not
  collapsed; the link check removed in the domain or in the transport; the limit 51 in the domain
  or the transport, or counted in bytes; a blank name `422`; the transport not normalizing;
  `exclude_if` removed; `Review.of` or the submission dropping the name; `bounded_name` accepting
  51+ or reading `""` as a name; the card dropping the line, moving it after the language, or
  losing `не указано`; the help line removed; the name logged on submit. (BRA-42 reversed the
  "a blank name `422`" rule; its own mutants are listed below.)
- **Mutation checks for BRA-42** (run by hand; all 22 turned a test red): an absent `name` key
  left absent (reported `missing`), filled with a default, or the field made `AuthorName | None =
None`; `null` passed through (`invalid`); the transport blank check removed, checked on the raw
  value before normalization, or removed together with `minLength` (only the domain left); invisible
  characters not removed by `normalize_author_name`; the domain blank check removed or done on the
  raw value; the reason renamed in `FieldReason`, in `RuleViolation`, or raised as `missing` or
  `too_short`; the `required` mapping dropped from the error handler; `minLength: 1` dropped from
  the schema; the listed `name` made non-nullable, always emitted, or nullable in the schema; a
  legacy review without a name dropped by `publish()`; a blank name raised from the model
  validator so it hides the other fields; the domain checking the name before the text. Removing
  the `= None` default of the listed `Review.name` is an **equivalent mutant**: `exclude_if` keeps
  the published schema identical and `Review.of` always passes the name.
- **Edge cases probed for BRA-42:** `{}` reports the four `missing` fields and `name` `required`
  last; 25 unknown fields never push the name error past the 20-error cap; `"null"` is a valid
  name. A name of only Hangul fillers, a Braille blank or a lone combining mark was accepted here;
  BRA-43 made it `required` (see below).

### Normalization (BRA-43, BRA-44, BRA-50, BRA-51)

- **Blank look-alikes** (`tests/domain/test_review.py`): `BLANK_LOOKALIKES` is exactly U+115F,
  U+1160, U+3164, U+FFA0, U+2800 (the assigned default-ignorable code points the category filter
  keeps, plus the Braille blank). Each one alone, twelve in a row, at the edges, inside a word, on
  blank lines, after an RLO, next to a joiner (`👩‍⠀` → `👩`, `a‍⠀b` → `a‍b`) and between two runs
  of marks (merged and capped at 4) is removed. Real Hangul is kept: syllables, compatibility jamo
  `ㅋㅋ`, conjoining jamo (`ᄀ` + `ᅡ` → `가`), archaic `ᅚ`. `Anna⠀Maria` → `AnnaMaria`, never a
  space, so `site⠀.com`, `siteㅤ.com` and `site.ﾠcom` stay links.
- **Unusable code points (BRA-50):** `is_unusable_code_point` holds exactly 66 + 3,866 code
  points, all of them `Cn` or `Cf`, every non-character among them (a sweep of U+0000–U+10FFFF).
  Every non-character, plane by plane, and the edges and middles of the reserved ranges (U+2065,
  U+FFF0, U+FFF4, U+FFF8, U+E0000, U+E0002, U+E0080, U+E00FF, U+E01F0, U+E0800, U+E0FFF) are
  removed alone, twelve in a row, at the edges, inside a word, on blank lines, next to a joiner,
  between `e` and U+0301 (composed `é`) and between two runs of marks (merged, capped at 4).
  Kept: U+FDCF, U+FDF0, U+FFEF, U+FFFC, U+FFFD, U+1FFFD, U+DFFFD, U+E0100, U+E01EF, U+E1000, and
  code points Unicode 15.0 does not know (U+0378, U+1FAE9, U+1FAC6, U+1FAEA, U+2EBF0); U+FFFC,
  U+FFFD and those are each a valid one-character name. `site\uFFFF.com` and `site.\U000E0FFFcom`
  stay links. `unicodedata.unidata_version` is pinned to `15.0.0` by a test.
- **Visible base and the start (BRA-51):** a lone mark, marks only, a lone VS16, keycap or CGJ,
  marks between spaces or lines, two marks around a joiner, a mark between fillers → `""` (name
  `required`, text and translation `too_short`). Kept: a lone spacing mark `ः`, a skin tone, `🧠`,
  `1⃣`, `❤️`, a mark after a space and a letter, `.`. The value starts at its first visible
  character: a mark before a letter, after a leading space, before a space or a joiner, marks and
  a CGJ across a line, a mark between a filler and a non-character, six marks before `e` + U+0301
  are all dropped (`é`); a leading spacing mark (`ःAnna`, accepted: it may draw a dotted circle),
  a mark after a line break or an inner space and marks after a base are kept. A legacy original
  with a leading mark and a non-character equals its unchanged translation (`is_untranslated`).
- **Limits:** `x`×50 + 10 fillers → 50 accepted; 25 + 30 Braille blanks + 25 → 50 accepted;
  `x`×51 + a filler `too_long`; 60 fillers `required` (was `too_long`).
- **One pass:** `x` + 4 marks + two joiners + a mark → 4 marks; the same with a zero-width space;
  `e` + two joiners (or a filler, or a ZWSP) + U+0301 → composed `é`, NFC. The transport test
  `test_doubled_joiners_between_combining_marks_never_store_more_than_four_in_a_row` stays as an
  endpoint guard; it no longer depends on the second pass. The moderator's translation is stored
  normalized in one pass (`test_moderation.py`).
- **Property tests:** 3,000 seeded hostile inputs each for `normalize_review_text` (seed 4042)
  and `normalize_author_name` (seed 4040), pools with fillers, CGJ, VS16, keycap and a spacing
  mark, and since BRA-50 non-characters, reserved ranges, VS17, U+0378 and U+1FAE9, **one pass**:
  the same input gives the same output twice, the output is a fixed point, NFC, trimmed, empty or
  starting with a visible character, no run over 4 marks, no joiner next to whitespace, another
  joiner or an edge, no blank look-alike, no removed category and no unusable code point. Probed
  once by hand beyond the seeds: every code point (U+0000–U+10FFFF, surrogates skipped) in 7
  contexts through both functions is a fixed point, NFC, capped and free of look-alikes; for
  BRA-50 / BRA-51 (15,568,896 outputs) also starting with a visible character and free of unusable
  code points, and against the previous normalizer the only differences are an unusable code point
  removed (53,690) or leading non-visible characters dropped (7,992).
- **Mutation checks for BRA-43 / BRA-44** (run by hand; all 14 turned a test red): each of the
  five code points left out of the set; whole Hangul blocks removed instead; the look-alikes turned
  into spaces; the visible-base rule removed; marks counted as a base; the joiner counted as a
  base; a letter-or-digit rule instead (refuses `🧠`); the mark cap before the joiner removal (the
  old order); NFC before the joiner removal; the look-alikes removed after the joiner removal; the
  translation stored raw; the card name unquoted (BRA-44's quotes; BRA-51 replaced them); the
  transport normalizing the name on its own; the letter condition of `is_untranslated` read on the
  raw original.
- **Mutation checks for BRA-50 / BRA-51** (run by hand with bytecode caching off; 35 of 37
  turned a test red): each of the five ranges dropped; the nFFFE / nFFFF check dropped or masked
  with `0xFFFF`; each range bound moved inwards by one (eight); U+FFEF and U+E1000 taken in;
  U+E0100–U+E01EF taken in; every `Cn` removed instead (U+FFEF, U+1FAE9 kept); unusable code
  points turned into spaces; removed after the joiner step or after NFC; the start rule deleted;
  only marks skipped (not spaces and joiners); the first visible character dropped too; `Mc`
  skipped; the rule applied after every line break; trailing marks dropped as well; the card name
  back in quotes on the label line; the prefix dropped; the prefix on the legacy line; `»`
  replaced in the name. Widening U+2065 to U+2064–U+2066 or U+FFF8 to U+FFFB and splitting
  U+E0000–U+E00FF around the tags change no output (the neighbours are `Cf`) but turn the
  exact-set test red. Equivalent and surviving: `.strip()` as `.rstrip()` (leading whitespace is
  never a visible character) and the order of the checks in `visible_character`.
- **Edge cases probed:** a name ending in a joiner and a filler loses both; `ᄀ` + U+1160 + `ᅡ`
  becomes `가`; U+0344 (NFC expands it to two marks) is capped after NFC; a legacy original
  `ㅤ👍👍👍` can keep `👍👍👍` as its translation. BRA-50 / BRA-51: `\n` + U+0301, U+0344, VS17
  and CGJ before a letter are dropped at the start; a joiner left after a removed non-character
  goes too. Accepted: a leading spacing mark stays (`ःAnna`); an unassigned code point outside
  the fixed ranges counts as visible (it draws a box or a newer glyph).
- **Stored data:** nothing is rewritten; a stored name that the rule now refuses loads, is
  approved and listed unchanged (`bounded_name` checks only the length).

### Routing and the envelope

- Any unknown `/api` path, a wrong method (with the exact `Allow`), `HEAD` on every `GET` (the
  `GET`'s status and headers; the cached `200`s without `Content-Length`, BRA-38), and an
  unhandled exception all answer the envelope.
- No forwarded path (BRA-33): `/api/index` and `/api/index.py` are `404` with any query, for
  `GET`, `HEAD`, `POST` to the visit counter and the Telegram webhook, and with an oversized body;
  `__path` and `__api_path` on `/api/reviews` and `/api/stats` are `422 unknown_field`, never
  stripped. Every former rewrite shape (with and without `__api_path`, either parameter order,
  `_%5Fpath`, an encoded `__path` value, a spelling of `index` with `%`) is `404` or `422`,
  `no-store`, without `Location` and without a store read. The tests must keep killing the mutant
  that puts the forwarded-path stripping back.
- Canonical query (BRA-26, `tests/transport/test_canonical_query.py`): every case of the table in
  `api-contract.md` → "Canonical query form": percent-encoding of names and values in both hex
  cases, empty segments, `GET` and `HEAD`, through every spelling of the path (canonical, first,
  last or every letter encoded), each `308` with the exact `Location`, `no-store`, an empty body
  and no store read; letter case, duplicates, unknown parameters, empty and invalid values, each
  still `422` without `Location`; a double-encoded value (`r%2575`) is decoded once and stays
  `422`. Two property sweeps: random renderings of valid requests each reach exactly their own
  canonical URL, which answers `200` with no further redirect; and over generated junk, only
  canonical URLs ever get a cacheable answer. The tests must keep killing these mutants: invert
  the comparison, compare the decoded query instead of the raw one, `307` instead of `308`, drop
  `/api` from `Location`, skip the stats redirect, let the redirect be cached, run it before the
  duplicate check, redirect stats before the unknown-parameter `422`.
- Encoded path (BRA-33, `test_canonical_query.py`, `test_command_costs.py`): a `%` anywhere in the
  raw path of a valid request (`/api/%72eviews`, `/api/stat%73`, `/api%2Freviews`, `/%61pi/…`,
  combined with an encoded query) is one `308` straight to the canonical URL, for `GET` and
  `HEAD`, checked both through the test client and on a hand-built ASGI scope whose `path` is
  decoded and whose `raw_path` keeps the bytes, as uvicorn builds it; the same paths with an
  invalid query stay `422`; a scope without `raw_path` is judged by its query alone. The no-loop
  property: over 600 seeded random targets (random letters encoded, random hex case, random
  prefix spellings, random renderings of the query), every non-canonical target gets `308` to its
  canonical URL, the `Location` never holds a `%`, and that URL answers `200` and is cacheable;
  only the canonical target is ever `200` directly. Through the counting runner every encoded
  path costs 0 commands and the three canonical URLs cost 2, 2 and 3. The tests must keep killing
  these mutants: drop the `%` check; test the decoded `path` instead of `raw_path`; default a
  missing `raw_path` to a `%`; read `raw_path` without a default; build `Location` from the
  request; `307`; `or` turned into `and`; skip the check for the stats; run the stats path check
  before the unknown-parameter `422`.
- `HEAD` without a store read (BRA-38, `test_command_costs.py`, `test_errors.py`,
  `test_middleware.py`, `test_reviews_flow.py`, `test_visits_contract.py`): through the counting
  runner a `HEAD` on the three canonical URLs, repeated, costs 0 commands and the `GET`s after it
  still cost 2, 2 and 3; a `HEAD` with `limit` 0–101 in both languages, a missing, invalid or
  repeated `lang`, a query on the stats, a non-canonical query or an encoded path costs 0 too. The
  cached `HEAD` `200` has every header of its `GET` except `Content-Length` (absent, no
  `Transfer-Encoding` either), `Content-Type: application/json` and an empty body; every other
  `HEAD` (health, the schema, `308`, `404`, `422`, `503`) has exactly the `GET`'s headers,
  `Content-Length` included. With the configuration missing a `HEAD` is the same `503`; with the
  store down it is `200` while the `GET` is `503` (the store raises if touched, so the `200` proves
  it was not read); with either, a bad URL is still the `GET`'s `308` or `422`. An oversized body on
  a cached `HEAD` is the body-limit `422`. On a hand-built scope the mark is set only for `HEAD`,
  in a copy of `scope["state"]` (the state passed in is unchanged). The tests must keep killing
  these mutants: the `HEAD` branch removed or moved after the store read; the branch before the
  configuration check; the mark never set, or read as always true; `Cache-Control` replaced,
  dropped, or the list policy on the stats; `Content-Type` dropped; `content-length: 0` kept;
  status `204` or `202`; the body not stripped; the state mutated in place; the canonical check,
  the repeated-parameter check or the stats query check skipped for `HEAD`; `Content-Length`
  dropped from every `HEAD`. `flag is True` → `flag is not False` is an equivalent mutant: only
  the middleware sets the mark, and always to `True`.
- Cache keys (BRA-31, `test_canonical_query.py`, `test_command_costs.py`): every `limit` form that
  was `200` or `308` (values 1–100 in both languages, reordered, encoded, with empty segments) is
  `422 unknown_field`, `no-store`, without `Location` and without a store read, for `GET` and
  `HEAD` through every spelling of the path; through the counting runner `limit` 0–101 in both languages costs 0
  commands and each of the two canonical URLs costs 2. Two census sweeps over generated junk,
  former limits and renderings, through every spelling of the path and every former rewrite shape,
  for `GET` and `HEAD`: exactly two URLs without a cursor get a cacheable list answer, exactly one a
  cacheable stats answer; with a cursor only the canonical URL of a signed cursor is cacheable
  (BRA-46, see "Review list pages"). The first page holds the 6 newest (60 approved → 6, 5 → 5;
  300 → 6 for 2 commands), and a store answering more than the page is a `500`, never cached. The path
  variants of "Cache keys" in the engineering guide that are `404` (trailing slash, case, double
  slash, dot segments raw and encoded, path parameters, encoded non-ASCII paths, a double-encoded
  letter, a lone or malformed `%` escape, an encoded NUL, slash or `?`) are pinned on the ASGI scope for `GET` and `HEAD`. A
  cacheable answer carries no `Vary` and is the same whatever `Origin`, `Accept-Language`,
  `Cookie` or `Accept-Encoding` says. The tests must keep killing these mutants: `extra="ignore"`
  on the list query, `limit` accepted and ignored, page size 5 or 7, `limit=50` redirected
  (`308`), an explicit `limit` in the canonical form, the use case bypassing the page size, the
  published `maxItems` dropped, `redirect_slashes=True`.
- The local proxy exists only for `next dev` with `NODE_ENV=development`; every other phase and
  `NODE_ENV` pair yields the deployed rewrites and identical headers (`api-rewrites.test.ts`).

### Abuse controls

- A missing, empty, expired or reused Turnstile token → `403 turnstile_failed`, and no review is
  stored.
- Turnstile verification itself times out → the request fails closed, it does not pass.
- Over the limit → `429 rate_limited`. The limit is keyed by the hashed client, and two clients
  never share a bucket. Questions are the exception: one cap for everybody (BRA-58, below).

### Review lifecycle — the state machine

- `pending → approved` and `pending → rejected` are the only transitions. Approving a rejected
  review, rejecting an approved one, or approving twice is refused.
- A `pending` or `rejected` review never appears in `GET /api/reviews`, in any language.
- The same Telegram update delivered twice changes state once.
- A rejection that lands between the lookup and the approval wins (the scripts are the guard).
- Approving or rejecting an **approved** review changes nothing: the hash, both indexes and
  `reviews:published` are compared key by key before and after. A guard test lists every script
  that writes; adding one fails it until the projection invariant is considered.

### Review list projection (BRA-26)

`tests/infrastructure/test_published_reviews.py`. The member is built in Lua and parsed in Python,
so every test goes through both:

- Round trip through the real store path (add, approve, list) for Cyrillic, 4-byte emoji, `|` and
  `:` inside text and translation, a text that looks like a member, newlines, the maximum length
  in bytes and in ASCII, raw NUL / RTL override / zero-width characters (a legacy hash is
  untrusted), the empty original-language slot; plus 400 generated reviews encoded by
  the Lua builder and parsed back, and a member measured in code points that must be refused.
  The same round trip (407 reviews, including a rebuild) was run once on a real Redis 8.
- Damaged members: empty, no colon, non-digit, signed or non-ASCII length, past the end, missing
  separator, trailing separator, invalid UTF-8, a 5,000-digit length, too few or too many fields,
  each field out of bounds, non-string members; and, so each check is tested on its own, a good
  member with exactly one fault: one separator replaced, one length signed, a last field without
  a colon. Each is skipped and logged once without any review text; the good ones stay. A
  separate truncation check was removed: mutation showed the separator check already catches it.
- Coexistence: the first read on a legacy-only layout equals the legacy read for limits 1–100;
  order by time when ids sort the other way, on the read and on the approve path; equal-time
  order; a migration over several `ZADD` batches; nothing approved builds nothing; a
  missing or damaged legacy hash is skipped like before; a review approved by old code is missing
  until the next new approve and back after it; `DEL` of the projection rebuilds it; old code
  still reads everything new code approved.
- The tests must keep killing these mutants: never migrate, re-read after an empty migration,
  limit off by one, missing field not empty, another separator, length off by one, id without a
  length, an odd batch size, the last batch dropped, the score lost; the member keeping `pending`
  or missing the translation; heal never, always, or without `DEL`; no projection write; approve
  on any status; parser accepting a missing colon, a signed length, a missing separator, any field
  count; slicing `str` instead of bytes; failing the whole list on one
  damaged member; field order changed; keys swapped; `str` members not read as UTF-8; and in
  `acquire_windows`: TTL never set, TTL reset on every increment, limit off by one, a missing
  counter read as 1 (killed by a window with a limit of one), a refused attempt that increments.

### Review list pages (BRA-46)

`tests/infrastructure/test_review_pages.py` (both stores, memory and fakeredis, through one
fixture), `tests/transport/test_review_cursor.py`, `tests/transport/test_review_list_pages.py`,
`tests/infrastructure/test_command_costs.py`, `tests/test_wiring.py`.

- **Walks.** 0, 1, 6, 7, 12 and 13 approved reviews give pages of `[0]`, `[1]`, `[6]`, `[6, 1]`,
  `[6, 6]`, `[6, 6, 1]`; every walk returns each approved review once, newest first, every
  `next` is the position of the page's last review, and the last page's is `null`. A full last
  page has `null`; one more approved review opens one. Walking 50 reviews equals the former list
  of 50. Pending and rejected reviews never appear. A review approved between two page loads
  never shifts the next page: one older than the cursor appears on it, one newer does not.
- **Ties.** Nine reviews in one millisecond whose ids differ between digits and letters and at
  the top byte, walked with page sizes 1–4 and 6: order is (time, id) descending and nothing is
  skipped or repeated across a boundary. `2 × TIE_ALLOWANCE + 4` ties walk exactly once through
  the overflow path. A cursor with only already-shown ties after it is an empty last page.
- **Removed and rebuilt.** The cursor of a removed review continues from its position (memory:
  deleted; Redis: projection, index and hash deleted, rebuilt by the cursor read). After the
  rollback `DEL` a cursor read rebuilds the projection and every page is identical. Legacy members
  (8 fields, no name) and named members (9 fields) page together. A damaged member at the end of a
  page is skipped but still moves the walk on (the cursor is its position); one without a readable
  id at the end of a page is a store failure (`503`). Scores are read in any Redis number format
  (`1764325800000`, `1.7643258e+12`); a fraction, `nan`, `inf`, a negative or a ≥ 2⁴⁸ score is
  damaged.
- **Random walks.** 40 seeds: up to 40 reviews over a few seconds with sub-second ties and random
  128-bit ids, random approvals and rejections before and between page loads, the same operations
  on both stores. Every page is identical on both, at most 6, only approved reviews; positions
  strictly decrease (no repeat), and every review approved before the walk started is seen.
- **Cursor.** Round trip at 0, 2⁴⁸−1 ms and the extreme ids, plus 500 seeded positions; the format
  is pinned (version, 6 bytes of ms, 16 bytes of id, 16 bytes of `HMAC-SHA256(secret, label ‖
payload)`); every one of the 39 bytes flipped (bits 0 and 7), a position swapped under the
  original tag, a signed unknown version, another secret, case swapped, a trailing newline, 51/53
  characters, `=`, `+`, `/`, space, non-ASCII: all refused. The previous secret is read, new
  cursors use the current one, and both keys are compared with `compare_digest`.
- **HTTP.** Both languages walk to the same ids, with the same cursors; a cursor works in the
  other language; page 1 has the 900 s policy and cursor pages the 86,400 s one, on `GET` and
  `HEAD`; a `HEAD` reads nothing. Forged, malformed, empty, bare, repeated, other-secret and
  percent-encoded-junk cursors are `422` (`cursor`, `invalid`), `no-store`, never a `Location`,
  never a store read; a forged cursor in a non-canonical spelling is a `422`, not a `308`. A valid
  cursor spelled otherwise (lang first, empty segments, encoded name, value or path) is one `308`
  to `?cursor=<c>&lang=<l>`. `limit`, `Cursor`, `__path` with a cursor are `unknown_field`. With
  the list unconfigured a cursor is a `503` before it is judged.
- **Cost.** A cursor page costs 2 (7, 13, 300 approved, near the start and the end), and 2 after
  ties within the allowance; more shown ties than the allowance cost 4; nothing after the cursor
  costs 2 (its review still there) or 3; a cursor read after the `DEL` costs `n + 5 + ⌈n/128⌉`
  once, then 2; on an empty store 4. 52 one-character forgeries and 100 foreign secrets, `GET`
  and `HEAD`, plus a `HEAD` on a valid page and a reordered valid URL: 0 commands.
- **Wiring.** A missing `REVIEW_CURSOR_SECRET` disables only the list and is named (also next to
  the storage variables); either cursor secret equal to `CLIENT_HASH_SECRET` disables the list,
  named without its value; a short secret fails at startup; neither secret is in the settings
  `repr`.
- **Real Redis, once.** The cursor walk was run on a local Redis 8.12 with real Lua: tied reviews
  with page sizes 1, 2, 3 and 6, the overflow path, parity with `memory.py` and the rebuild after
  `DEL`. Redis 8 returns these scores as plain integers, also round ones, so the exponent form was
  forced by a throwaway wrapper around `redis.call` that rewrote every score and the cursor's score
  to `%.17e` before the script and the parser read them. Not run against Upstash.
- **Mutants, each with the first test that kills it** (run by applying each fault to the source,
  running the files above with `-x`, and restoring; all 34 killed):

  | Mutant                                                                        | Killed by                                                                                                                        |
  | ----------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
  | tie order reversed in the Lua byte compare                                    | `test_reviews_with_the_same_time_are_ordered_by_id_across_page_boundaries[redis]`                                                |
  | every tie at the cursor's time skipped                                        | same                                                                                                                             |
  | the cursor's own review not skipped                                           | `test_a_walk_returns_every_approved_review_once_newest_first_and_ends_on_null[redis-7]`                                          |
  | no lookahead on page 1                                                        | same                                                                                                                             |
  | overflow fetch one short                                                      | `test_more_ties_than_the_allowance_are_still_walked_exactly_once[redis]`                                                         |
  | memory page one too long                                                      | `test_a_walk_returns_every_approved_review_…[memory-7]`                                                                          |
  | the 7th item fetched and returned                                             | `test_a_walk_returns_every_approved_review_…[redis-7]`                                                                           |
  | `more` set on a page with nothing after it (Lua, memory)                      | `test_a_walk_returns_every_approved_review_…[redis-0]`, `[memory-0]`                                                             |
  | `nextCursor` never set                                                        | `test_a_walk_returns_every_approved_review_…[redis-7]`                                                                           |
  | signature not verified                                                        | `test_a_forged_cursor_and_a_head_on_any_page_cost_no_command`                                                                    |
  | signature compared with `==`                                                  | `test_the_tag_is_compared_in_constant_time_against_every_key`                                                                    |
  | tag ignores the payload / the id (tampered score or id accepted)              | `test_a_forged_cursor_and_a_head_on_any_page_cost_no_command`                                                                    |
  | tag without the label                                                         | `test_the_format_is_version_milliseconds_id_and_a_labelled_truncated_hmac`                                                       |
  | version not checked                                                           | `test_a_signed_cursor_of_an_unknown_version_is_rejected`                                                                         |
  | previous secret ignored                                                       | `test_the_previous_secret_is_still_read_while_new_cursors_use_the_current_one`                                                   |
  | `fullmatch` → `match` (trailing newline accepted)                             | `test_a_cursor_ending_in_a_newline_is_rejected_although_a_dollar_would_match_it`                                                 |
  | cursor from the other language rejected                                       | `test_a_forged_cursor_and_a_head_on_any_page_cost_no_command`                                                                    |
  | `HEAD` on a cursor page reads Redis                                           | same                                                                                                                             |
  | non-canonical cursor spelling answered `200`                                  | same                                                                                                                             |
  | duplicate cursor accepted                                                     | `test_an_invalid_cursor_query_is_a_422_and_never_reaches_the_store[cursor={c}&cursor={c}…]`                                      |
  | parameter order reversed (lang first)                                         | `test_a_forged_cursor_and_a_head_on_any_page_cost_no_command`                                                                    |
  | pending review on a page (memory filter, `publish` guard)                     | `test_pending_and_rejected_reviews_never_appear_on_any_page[memory]`, `test_drops_a_pending_review_but_keeps_the_store_position` |
  | memory ties in insertion order (memory differing from Redis)                  | `test_reviews_with_the_same_time_are_ordered_by_id_across_page_boundaries[memory]`                                               |
  | one cache policy for every page                                               | `test_walking_the_pages_returns_every_approved_review_once_newest_first[ru]`                                                     |
  | overflow path removed                                                         | `test_more_ties_than_the_allowance_are_still_walked_exactly_once[redis]`                                                         |
  | cursor read never rebuilds                                                    | `test_the_cursor_of_a_removed_review_continues_from_its_position[redis]`                                                         |
  | cursor read rebuilds without `EXISTS`                                         | `test_a_cursor_with_nothing_after_it_costs_two_or_three_when_its_own_review_is_gone`                                             |
  | cursor secret equal to `CLIENT_HASH_SECRET` accepted (the comparison skipped) | `test_a_cursor_secret_equal_to_the_client_hash_secret_disables_the_list_without_logging_it`                                      |
  | missing secret not refused                                                    | `test_a_missing_cursor_secret_disables_only_the_list_and_names_it`                                                               |
  | position bound not enforced                                                   | `test_a_member_position_that_cannot_be_a_cursor_is_damaged[negative-score]`                                                      |
  | a score with a fraction accepted                                              | `test_a_score_that_is_not_whole_milliseconds_is_damaged[1.5]`                                                                    |

  The first killer is listed; most mutants also fail the dedicated test named after them.

### Moderation webhook and the moderator's translation (BRA-7)

- **Secret:** missing, empty, a prefix, one character longer, another case, padded → the same
  `404` as an unknown path, and no claim, store or chat call.
- **Allowlist:** a stranger in the moderator's chat, the moderator in another chat, a bot with the
  moderator's id → nothing happens and no storage call is made.
- **Malformed or unsupported updates** with the right secret → `200`, nothing claimed.
- **Buttons:** any callback data that is not exactly `m:a|r:<lowercase uuid>` → "unknown action".
- **Translation:** the review limits after the same normalization, except a minimum of **2**:
  1 → too short, 2 → accepted, 1000 → accepted, 1001 → too long (astral emoji count as one),
  invisible-only, fillers-only or marks-only → too short, a link → refused; stored normalized in
  one pass (marks capped after joiners, NFC). After a refused reply the prompt still works.
- Not a reply, a reply to some other message, a non-text reply, a second reply, a reply after a
  rejection → a notice and no change. A command sent as a reply to a prompt is the translation.
- The translation is stored for the **other** language than the original, for both languages.
- **Failures:** Redis down → "try again", for a tap as the callback answer and as a chat message, for
  a message only in the chat (BRA-37); a failed callback answer still leaves the chat message; a
  prompt that was sent but not stored → "try again", never "reply now", and one callback answer; Telegram down while telling that → swallowed and logged;
  a prompt that could not be sent → no mapping and no "reply now" answer; a card that cannot be
  edited → the approval still stands; a failing bot never changes the visitor's `202`.
- **`/pending`:** oldest first, at most 10, the full count reported, decided reviews excluded, the
  5 s budget checked after each card (so at least one card is sent).
- **Orphan pending ids (BRA-23, `test_redis_store.py`):** an id without its hash, first, middle,
  last, several or all, is removed from the index and not counted, and the next read is identical;
  only the page read is cleaned, orphans beyond it stay counted until read; a damaged hash and a
  decided status in the index are kept and counted; no key but the pending index changes. Cost
  (`test_command_costs.py`): `3 + k`, plus 1 per orphan removed, and the next read is back to `3 + k`.
- **Orphan log (BRA-35):** a call that removed ids writes one `pending_orphan_removed` warning with
  the number removed, visible at the default level; a call that removed none writes nothing; a
  reply without both counts, or with a negative or non-integer one, fails closed and logs nothing.
- **Leftover copies (BRA-34):** a tap on a second copy of a rejected review, with either button,
  clears that copy and says "already rejected"; `/help` tells the moderator to do it.
- **Identical translation (BRA-23):** the original exactly, in another case, with invisible
  characters and surrounding whitespace, with tabs for spaces → `SAME_AS_ORIGINAL`, still pending,
  card untouched, and the same prompt then accepts a real translation. A review of emoji, digits or
  symbols alone can keep its text; one character more or less, or extra words, is a translation.
  Domain: casefold (`ß` / `SS`), NFC against NFD and CJK count as identical; inner double spaces do
  not.
- **Interrupted update (BRA-23, accepted):** an update whose use case raised an unexpected error is
  dropped as a duplicate when Telegram retries it: no store or chat call, logged `duplicate`.
- **Logs:** no token (assert with DEBUG logging, `httpx` included), no webhook secret, no Telegram
  error description, no review text, no translation, no moderator message.
- **Mutation checks** (run by hand, every one must turn a test red): secret check always true;
  allowlist without the chat, the user or the bot check; the update claim skipped; each Lua
  script without its `pending` guard; the tombstone keeping content; the translation stored in the
  original language; the translation logged; the minimum lowered to 1; the text rules skipped;
  `>=` → `>` in the budget; the webhook body limit dropped; a rejected card repeating the text;
  `httpx` logs left at INFO; "not modified" tolerated on every method; the prompt key without the
  chat; the lookup→approve race reported as approved. For BRA-23 also: the identical check skipped,
  refused but approved anyway, or answered with another notice; the texts compared without
  normalization, case-sensitively, with `lower()` instead of `casefold()`, or as a substring; the
  letter condition dropped, inverted or requiring all letters; the orphan never removed, still
  counted, still listed (killed by "no `review_record_skipped` for an orphan"), its hash deleted
  instead of its index entry, a damaged hash removed too, or the whole index scanned. For BRA-37
  also: a failed tap not answered, answered with another notice, or without the chat message; a
  message answered as a tap; the prompt announced before it is stored; a failed callback answer not
  swallowed. For BRA-34: a settled tap leaving the copy as it was; the help line removed.

### Redis answers and damaged values (BRA-37)

- **Provider answer** (`test_upstash.py`, through a mocked HTTP transport, never a fake `Evaluate`):
  the request, its timeouts and the decoded answer equal those of the official client; a non-ASCII
  token fails the call, not the construction; a value or a body that is
  not UTF-8, not base64, non-ASCII base64, `null`, a list, a string, no `result`, an object as the
  result → a store failure with `operation` and the exception type, for a lookup, `/pending` and the
  public list; a body that is not JSON and the quota reply → unreachable; other error replies → not.
- **Programming errors stay visible:** `ZeroDivisionError`, `ValueError`, `AttributeError` and
  `AssertionError` from the call itself, a request that cannot be encoded, and an error while
  sending all escape.
- **Stored values** (`test_redis_store.py`): `created_at` at −1, 0, the last millisecond of the year
  9999, one past it, 2^48, 1e20 (`OSError`), ±1e22 (`OverflowError`), 400 and 5,000 digits; bytes that
  are not UTF-8 in a value, the status or a field name → damaged on lookup, skipped in `/pending`,
  the good record still listed and the total unchanged.
- **Wrong-shaped answers:** every adapter method names its own script and the exception type and
  logs nothing itself; through the app they write one `service_unavailable` line.
- **Mutation checks** (run by hand with `PYTHONDONTWRITEBYTECODE=1`: two mutants of the same size
  written in one second otherwise share a stale `.pyc`; every one must turn a test red): the range
  check removed, one-sided, off by one at 0 or too low; only `OverflowError` caught; the UTF-8
  conversion removed or lossy; `reading` without the operation, the cause or one of its exception
  types, with the message instead of the type, or logging; each `reading` site unwrapped or naming
  another script; `as_expected` accepting a bool or any integer; the limiter range off by one;
  `ValueError` or `AttributeError` dropped from the decoding failures, or narrowed to
  `UnicodeDecodeError`; `JSONDecodeError` not kept unreachable, or an undecodable answer made so; the
  runner catching `Exception`, `ValueError`, `AttributeError` or `AssertionError`; the guard put
  around the whole request; the key count, the keys, the telemetry flag or the base64 header changed; httpx's default
  timeout; the headers passed to the client constructor.
  Moving the upper bound between the years 10000 and 10889 is equivalent: `datetime` refuses those
  years itself.

### Visit counter (BRA-8)

The `VisitCounter` cases run in the shared storage contract suite, over the memory adapter and the
Lua scripts in fakeredis. **fakeredis models a HyperLogLog as an exact set**, so the suite checks
semantics (repeats, folding, caps), never estimation accuracy; the `integration` test runs the
scripts on real Upstash.

- **Counting:** the same visitor twice in a day counts once; another browser or another /64 is
  another visitor; one /64 is one visitor; a new UTC day's salt counts the same person again, and
  the hash itself differs between days (assert the derivation, not only the count).
- **Folding:** the first visit of a day folds the previous day into `total` exactly once; a gap of
  several days folds only the last active day; after midnight and before any visit `today` is 0 and
  `total` is kept; a request one day behind the open day never reopens it; an open day far in the
  future is folded by the next honest visit; the folded day's key is deleted; `total ≥ today`.
- **The UTC day:** 23:59:59.999999 and 00:00:00, a clock in another zone, month, year and leap-day
  rollovers.
- **Caps:** the request cap at limit and limit + 1; repeats spend it, never the visitor cap; the
  visitor cap allows exactly its limit; a new clock hour opens both; caps are per client; a request
  over the cap leaves every `visits:*` key untouched; a class of 30 pupils × 20 pages is never
  limited; `Retry-After` is the seconds to the end of the hour.
- **Filters:** a missing or blank `User-Agent`, a crawler, a `Sec-Fetch-Site` that is present and
  not `same-origin` → `204` and no counter call; a phone whose name contains "bot" (Cubot) is
  counted; a missing `Sec-Fetch-Site` is counted; the `User-Agent` is cut at 512 characters.
- **Failures:** missing, empty or unparsable address → `503` before the counter; missing storage →
  both endpoints `503`; missing `CLIENT_HASH_SECRET` → only `POST` is `503`; missing Turnstile
  configuration changes nothing; an answer of the wrong shape → `503`, never cached.
- **Fail-open (BRA-28, `tests/transport/test_plan_limit.py`):** through the real
  `BoundedScriptRunner` and Redis adapters, the plan-limit reply (exact and with Upstash's
  `Limit: …, Usage: …` suffix), the daily-limit reply, a connection error, a read timeout, an
  `OSError`, a non-JSON body and the 2 s timeout → `POST /api/visit` is `204`, `no-store`, after
  **one** call, logged once as `visit_not_recorded` with `operation` and `error` and never the
  reply text. Every
  other Redis reply (`WRONGTYPE`, a Lua error, `WRONGPASS`, `NOSCRIPT`, a decoding error, the quota
  text without its `ERR` prefix), a `KeyError` / `TypeError` from the client and an answer of the
  wrong shape → still `503`; a programming error → `500`. At the plan limit the stats, the list and
  a submit are `503` with `no-store`, and health makes no call.
- **Packed window (BRA-28, `tests/infrastructure/test_redis_store.py`):** the window is one string
  `visitors × 2³² + requests` with its TTL set once; a refused request adds a request and never a
  visitor; both caps exact at 1,000,000 (`test_wiring.py` refuses 1,000,001 and accepts
  1,000,000); a flood of 2³¹ requests never becomes a visitor; the old hash window and the new
  string never collide and share the day (the old script is in `tests/legacy_scripts.py`).
  `test_command_costs.py` asserts the old and the new costs side by side, including the busiest
  hour of one address (4,621 → 3,721).
- **Stats:** cached `s-maxage=900, stale-while-revalidate=900, stale-if-error=86400` (the list:
  the same with `stale-if-error=604800`); any query parameter → `422` and never cached; `HEAD` as
  `GET` without a store read and without `Content-Length` (BRA-38).
- **Privacy:** after visits, a bot and a refusal, neither the stored data nor the DEBUG logs contain
  the IP, the address group or the `User-Agent`.
- **Mutation checks** (run by hand, every one must turn a test red): each cap's comparison moved by
  one or removed; visitors counted on repeats; no `EXPIRE` on the address window; no rewind guard,
  or an unbounded one; the folded day kept or not deleted; the open day never recorded; the fold
  adding nothing; `today` only on an exact day match; `closed` ignored; the salt without the date;
  the hash without the `User-Agent`, on the raw address, or keyed with the secret instead of the
  salt; the cross-site check removed, or a missing header skipped; the bot filter removed; the
  `User-Agent` not cut; the day in local time; a limited outcome not raised; the `User-Agent` or
  the address logged; the stats cache header dropped or set to the reviews' value; query
  parameters allowed; a missing address passed through; the visit write made to need Turnstile.
  For BRA-28 also: `EXPIRE` never, on the second request or on every request; each cap moved by
  one, removed, or read from the wrong part of the window (the whole value, the request part); a
  new visitor added as a request, on repeats, or never; the unit `2²⁰` (killed by the flood test),
  `2⁵³` or not passed; the old key name; fail-open on any `DependencyUnavailableError`, on any
  exception, without its log, reporting `counted`, retrying, or not at all; the runner never or
  always unreachable; every, no, or any-position Upstash reply taken as a quota reply; the quota
  text without `ERR`; the daily reply dropped; a non-JSON body not unreachable; decoding errors
  unreachable; the caps' upper bound removed or one lower; each cache header reverted, without
  `stale-if-error`, or with the other endpoint's value. Two mutants are equivalent and survive by
  design: `math.floor` dropped from the visitor part (the request part is always below 2³², so
  `V + r/2³² ≥ C` exactly when `V ≥ C`) and `TimeoutError` dropped from the unreachable failures
  (it is an `OSError`).

### Questions for the psychologist (BRA-58)

Files: `tests/domain/test_question.py`, `tests/application/test_questions.py`,
`tests/transport/test_questions_contract.py`, and the question cases in the shared suites.

- **Name:** omitted, `null`, empty, spaces, zero-width and bidi characters, a lone surrogate, a lone
  mark or variation selector, 60 fillers, 60 non-characters → delivered as anonymous, never an error
  and never `required`. 50 code points accepted (ASCII, four-byte emoji, 50 + 10 fillers), 51
  `too_long`; a link `links_not_allowed`; a number, `0`, `false`, a list or an object `invalid`.
- **Text:** the boundaries of a review (9/10, 1000/1001, emoji, fillers, a leading mark, links). A
  seeded differential test gives 3,000 hostile text and name pairs the review's verdict, with the one
  exception that a blank name is anonymous.
- **Invalid input reaches nothing:** no Turnstile call, no slot, no message, no count. All bad fields
  are reported together and no value is echoed.
- **Delivery:** every Telegram failure (timeout, no connection, its `429`, `400`, `ok: false`, not JSON,
  `502`) is `503` after exactly one call, uncounted, with the slot given back; the same token is then
  `403`, and a fresh one is delivered. Five concurrent posts with one token send one message.
- **Counting:** the counter is read during the send and is still unchanged; any Redis error on the
  increment is still `202`, is not retried and is logged once.
- **Cap:** shared by every address, exact under concurrency, `Retry-After` to the end of the hour,
  never spent by failed deliveries, and a slot goes back to the hour it was taken from. A seeded walk
  on both stores mixes bursts, failures and hour changes: no hour delivers more than the cap, and the
  total is exactly what was delivered.
- **Message:** the whole payload is compared, with names and texts that copy the header, the `│ `
  prefix or a full review card: three header lines, a blank line, then exactly the text; no
  `parse_mode`, no `reply_markup`. With a contact the header has two more lines, after the name. The
  longest is 2,126 UTF-16 units, 2,392 with a contact.
- **Stored:** after a delivery, with or without a contact, Redis holds three keys (the total, the hour's
  slots, the token claim), all with the value `1`; nothing the visitor wrote.
- **Stats:** the suites for canonical URLs, `HEAD`, cache keys and the plan limit run over
  `/api/questions/stats` too: one cache key, 2 commands for a `GET`, 0 for everything else.
- **Mutation checks for BRA-58** (scripted on copies of the package; all 77 turned a test red). Rules:
  the blank-name rule dropped or read on the raw value; the name or text stored raw or not validated;
  limit 51; the link check dropped in the transport or in both layers; the name required, refused as
  `null`, or with its limit on the nullable type (a `500` on `null`); extra fields or lenient JSON
  accepted. Flow: the human check, the claim or the cap removed, or moved before or after its
  neighbour; a refusal ignored, unlogged or with a wrong `Retry-After`; the slot not released,
  released after a success or into the wrong hour; a failed release hiding the Telegram error; a
  failed delivery answered as a success, blamed on the store or sent again; counted before the send,
  twice or never; a failed count raised, silent, or tolerated only for outages. Message: the header, the
  prefix, the blank line or the order changed; `parse_mode` or buttons added; anonymous shown like a
  legacy review. Redis: the prefix dropped; a TTL on the total; a missing or negative total; release
  as a no-op, a bare `DECR`, a `DEL` or only the first window; unchecked answers. Stats: the query check,
  the cache header or the `HEAD` branch dropped or misplaced. Settings: the cap's bounds, default and
  use; the Telegram variables each flow needs; test keys in production; the replay guard not wired.
- **Contact (BRA-62), rules:** omitted, `null`, and every blank name above → no contact. Handles of 4 / 5 /
  32 / 33 characters, inner space, no `@`, fullwidth and Cyrillic letters, a non-ASCII digit. The Kelvin
  sign, the long s and the dotless i in a handle, a local part, a domain and a last label are `invalid`;
  every code point that NFC, NFKC or case mapping turns into ASCII is refused, and no non-ASCII code point
  matches either pattern. Emails with
  each part at its limit and one over (local 64 / 65, label 63 / 64, whole address 254 / 255), dots and
  hyphens at the edges, two `@`, no dot, one-letter or numeric last label, IP address, punycode. Malformed
  addresses are tested on `.zz` (`invalid`) and on `.ru` (`links_not_allowed`), because the link check
  knows only real suffixes. 20,000 seeded hostile values are compared with the same rules written without
  regular expressions (`expected_contact_verdict`); keep that oracle independent of the patterns.
- **Contact, no stalling:** repeated units at the 254 limit, and 4,000 of them straight into the patterns.
  A pattern that backtracks shows up as a test that **hangs**, not as a red one.
- **Contact, privacy:** delivered, not counted, Telegram down or echoing the message in its error,
  Turnstile down or refusing, over the cap, and every kind of `422`: the contact is in no log record of any
  logger at `DEBUG`, not in stdout or stderr, and not in the answer. The marker is a word that cannot occur
  in a file path, because a log record carries the path of its source file.
- **Contact, unchanged costs:** the delivered and the failed question are counted with and without a
  contact, with the same commands; Redis still holds the same three keys with the value `1`.
- **Mutation checks for BRA-62** (scripted on copies of the package; 77 of 77 caught). Each limit moved by
  one, each character class widened or narrowed, `fullmatch` loosened, the cap, a format or the link check
  dropped or reordered, the ASCII guard removed or moved, NFC folding let through, NFKC added, the raw or lowercased value kept, the contact lost between the layers,
  logged or echoed, and each part of the message changed. The backtracking pattern is caught by a hang, not
  by a red test. The length limit dropped from the model is caught only by the comparison with the
  committed schema, because the rule itself still answers `too_long`.
- **Equivalent:** a `null` default on the request `name` changes nothing in the published schema, because
  FastAPI leaves `null` defaults out of it.

### Logging (BRA-22)

- `tests/infrastructure/test_logs.py`: `LOG_LEVEL` default `warning`, any case accepted, a
  malformed value fails without echoing it; one handler however often the app is created, root and
  third-party loggers untouched; WARNING and above on stderr, the rest on stdout; records below the
  level dropped; one JSON line with only listed fields; an unlisted field, a `%s` argument and an
  exception message never written; newlines, U+2028, NUL, bidi and emoji stay on one ASCII line; a
  value JSON cannot encode is written as text; a closed stream is reported by `logging`, never
  raised. The allowlist test parses `src` and requires the logged keys and `LOGGED_FIELDS` to be
  equal.
- `tests/test_log_privacy.py`: through the real handler, the IP, `User-Agent`, client secret,
  review text, token, translation, webhook secret, Redis and provider replies and exception
  messages never reach stdout or stderr, also JSON-escaped; a failed visit and every other Redis
  failure write exactly one line with `operation` and `error`; every kind of Turnstile outage, a
  damaged record on an approve tap and on a translation reply, and removed orphans write exactly
  one line, asserted field by field (BRA-35).
- `conftest.py` sets `LOG_LEVEL=debug` for every test, so the DEBUG privacy assertions elsewhere
  see everything, and restores the package logger after each test.
- **Mutation checks** (run by hand, every one must turn a test red): the runner logging again; the
  detail dropped from either failure kind; `visit_not_recorded`, `service_unavailable` or
  `moderation_store_unavailable` without their fields; `log_fields` keeping empty values or
  renaming a key; the allowlist bypassed; the message interpolated; the exception message written,
  its type or its frames dropped; `ensure_ascii` off; `default=str` dropped; every level on stderr,
  or WARNING on stdout; a stream `ValueError` not handled; the level ignored; a handler added per
  app; the handler on the root logger; no formatter; the default level changed; the level read
  case-sensitively; `configure_logging` not called, or called after the wiring; `unhandled_error`
  without its type; an unlisted key logged directly or through `**kwargs`; a listed key nobody
  logs. For BRA-35 also: the verifier or the record parser logging its own line again; the operation,
  reason, detail, review id, dependency or cause dropped, renamed or replaced by an exception
  message or a provider body; the provider codes unsorted or not cut; `log_fields` leaving a key out
  or writing missing values; `count` unlisted; the script never counting a removal, counting from
  one, counting every id or spending one more command; the orphan event missing, renamed, below
  `warning`, written for zero removals, only above one, once per id or with the total; a negative or
  missing count accepted; the event written before the reply is validated; the listing read from the
  count.

### Privacy and output safety

- Logs never contain a raw IP, a Turnstile token, a secret or a full review text.
- Review text containing `<script>`, HTML entities or Markdown comes back from the API exactly as
  stored; escaping is the renderer's job, and the renderer renders text.

## What not to test

- **Not the happy path, five ways.** One anchor case is enough.
- **Not the framework, the Redis client or a provider SDK.** Test _your_ code at the seam with
  them, through a fake port.
- **Not private helpers directly.** Test the public behaviour.
- **No snapshot tests** of generated content.
- **Nothing that passes regardless.** A test with no meaningful assertion, or that mocks the very
  thing under test, is worse than no test.

## Determinism

Unit and application tests must be deterministic. Inject, never reach for:

- the clock (`now` is a parameter; the daily salt depends on it);
- randomness, ids and the salt itself (property-style tests use a seeded `random.Random(seed)`,
  never the global generator);
- Redis, Turnstile and Telegram (fake ports);
- the network.

A test that calls a real provider is not a unit test. Keep those in a separate, opt-in suite.

## Coverage

Coverage is a floor, not a goal (see the CI ruleset in
[`engineering-guide.md`](engineering-guide.md)). What matters is **branch** coverage of the error
paths above. The domain and application layers are held higher than the adapters; never chase
100% by testing getters.

## A good test for this API

1. Names the boundary or failure it protects, not "it works".
2. Has one clear reason to fail, and fails for that reason.
3. Is deterministic — same result every run, no real network, no wall clock.
4. Would go red if you broke the behaviour it describes.
