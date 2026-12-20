# API contract

The contract the site (BRA-25 footer counter, BRA-9 review form and list) builds against. Status
per endpoint is in the table below: **implemented** endpoints behave as described. A **planned**
endpoint would be registered with its final request and response models, validate its input,
answer `501 not_implemented` until its ticket lands and carry the `planned` tag in OpenAPI; none is
planned today.

## Source of truth

The OpenAPI 3.1 schema that FastAPI generates from the Pydantic models in
`apps/backend/src/neuroctivity/transport`. It is committed as
[`openapi.json`](openapi.json) and served at `/api/openapi.json`. This file is the human summary;
when they disagree, the code wins and this file is fixed in the same change.

| Artifact                              | Produced by         | Checked by                                                |
| ------------------------------------- | ------------------- | --------------------------------------------------------- |
| `.claude/backend/openapi.json`        | `make openapi`      | `make check` (`openapi-check`) fails when it drifts       |
| `src/shared/api/generated/schema.ts`  | `pnpm api:generate` | `pnpm api:check` (part of `pnpm run ci`) fails when stale |
| Response bodies and declared statuses | the routes          | backend contract tests validate them against the file     |

The generator is deterministic (keys sorted, two-space indent, trailing newline), so the diff of
`openapi.json` in a pull request _is_ the contract change. The frontend imports types only from
`@/shared/api` (`ApiSchemas`, `ApiPaths`, `ApiOperations`), never from the generated file.

There is no hand-written schema. There is no CORS: the API is same-origin (`/api/*`).

## Endpoints

| Method | Path                    | Status                          | Ticket | Success                        | Errors                  |
| ------ | ----------------------- | ------------------------------- | ------ | ------------------------------ | ----------------------- |
| `GET`  | `/api/health`           | implemented                     | BRA-1  | `200 {"status": "ok"}`         | 405, 500                |
| `GET`  | `/api/reviews`          | implemented, paged (BRA-46)     | BRA-6  | `200 ReviewList`               | 308, 422, 503, 500      |
| `POST` | `/api/reviews`          | implemented                     | BRA-6  | `202 {"status": "pending"}`    | 403, 422, 429, 503, 500 |
| `POST` | `/api/visit`            | implemented                     | BRA-8  | `204`, no body                 | 422, 429, 503, 500      |
| `GET`  | `/api/stats`            | implemented                     | BRA-8  | `200 {"today": n, "total": n}` | 308, 422, 503, 500      |
| `POST` | `/api/questions`        | implemented                     | BRA-58 | `202 {"status": "delivered"}`  | 403, 422, 429, 503, 500 |
| `GET`  | `/api/questions/stats`  | implemented                     | BRA-58 | `200 {"total": n}`             | 308, 422, 503, 500      |
| `GET`  | `/api/openapi.json`     | implemented                     | BRA-6  | the schema                     | 405                     |
| `POST` | `/api/telegram/webhook` | implemented (not in the schema) | BRA-7  | empty `200`                    | 404, 405, 422, 503      |

Every `GET` also answers `HEAD` with the same status and headers and an empty body; the `200` of
the three cached `GET`s is answered without a store read and without `Content-Length` (see
"`HEAD` (BRA-38)"). Any other
path under `/api` is `404 not_found`; a known path with the wrong method is
`405 method_not_allowed` with an `Allow` header listing the methods it accepts (`HEAD` included
wherever `GET` is). Trailing slashes are not redirected: `/api/health/` is `404`. The path is
matched before the body is read, so an unknown path or a wrong method is `404` / `405` whatever the
size of the body (BRA-20).

On production a Vercel Firewall rule (BRA-45) also limits one address to 150 requests per 10
minutes across every path starting with `/api/` except `/api/telegram/webhook`. Over it, the
firewall answers `429` itself, before the function: plain text, not the error envelope, without
`Retry-After`, so a client cannot expect the envelope on every `429`. The rule is described in
`engineering-guide.md` → "Vercel Firewall rate limit on `/api/*`".

## Reviews

### `GET /api/reviews?lang=ru|en` and `GET /api/reviews?cursor=<c>&lang=ru|en` (BRA-46)

| Parameter | Required | Values                                                                                |
| --------- | -------- | ------------------------------------------------------------------------------------- |
| `cursor`  | no       | the `nextCursor` of the previous page, sent back unchanged; absent for the first page |
| `lang`    | yes      | `ru`, `en` — the language to return                                                   |

The list is paged by a cursor. The first page is the **6** newest approved reviews
(`maxItems: 6`); `nextCursor` names the page after it, and `null` means nothing follows. The
client sends `?lang=<l>` for the first page and `?cursor=<nextCursor>&lang=<l>` for each next
one, **in that order** (alphabetical, see "Canonical query form").

There is still no page size parameter (BRA-31): the size is fixed, so every page has exactly one
URL and stays one CDN entry. An unknown parameter, `limit` included, is `422 unknown_field`, and
any parameter given twice is `422 invalid`: a query the contract does not describe cannot be used
to bust the cache. A valid query in any but its canonical form is `308` to the canonical URL.

```json
{
  "items": [
    {
      "id": "0b6f7c1e-4a3d-4f2e-9c8b-7a6d5e4f3a21",
      "rating": 5,
      "text": "Отличный курс.",
      "lang": "ru",
      "translated": false,
      "createdAt": "2026-11-28T09:15:00Z",
      "name": "Анна"
    }
  ],
  "nextCursor": "AQGiIW-6IAtvfB5KPU8unIt6bV5POiFmaNB_I2CduDMgTV2P3zv6"
}
```

**Order and stable pages.** Newest first by `createdAt` (milliseconds); reviews with the same
millisecond are ordered by id, descending (the lowercase UUID text). A page is the 6 reviews
**strictly after** the position (`createdAt`, id) of the previous page's last review, so:

- a page boundary never skips or repeats a review, ties included;
- approving a review never moves an existing review: a newly approved review older than a page's
  cursor appears on that page, one newer than it is not shown to a walk already past it;
- a walk can never show a review twice, even when the CDN mixes fresh and cached pages, because
  every page starts strictly after the last position shown;
- a review is missed by a walk only if it was approved after the cached copy of the page that
  would hold it was made (at most 30 minutes for the first page and 2 days for the others; see
  "Headers and caching").

**The cursor** is opaque to the client: 52 characters of unpadded base64url (`[A-Za-z0-9_-]`),
signed by the server. It holds a version, the last review's `createdAt` in milliseconds and its
id, and an HMAC-SHA256 tag (truncated to 128 bits) under `REVIEW_CURSOR_SECRET`. It does not hold
the language, so the same cursor works for `ru` and `en` and both languages share their page
boundaries. It continues from its position even if the review it names has been removed. The
client must never build, parse or modify one.

| Request                                                                                                 | Answer                                                                 |
| ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `?lang=ru`, `?lang=en`                                                                                  | `200`, at most 6 items, `nextCursor` a string or `null`                |
| `?cursor=<c>&lang=<l>`, `c` signed by the server                                                        | `200`, the up to 6 reviews after the position; `[]` and `null` if none |
| last page, including a full page of 6                                                                   | `nextCursor: null` exactly when no 7th review follows                  |
| a cursor from the other language                                                                        | `200`, the same reviews in the requested language                      |
| a cursor signed with `REVIEW_CURSOR_PREVIOUS_SECRET` (during a rotation)                                | `200`; its `nextCursor` is signed with the current secret              |
| `cursor` empty, bare, not 52 of `[A-Za-z0-9_-]`, tampered, other secret or environment, unknown version | `422`, field `cursor`, reason `invalid`                                |
| `cursor` given twice (any spelling)                                                                     | `422`, field `cursor`, reason `invalid`                                |
| `?cursor=<c>` without `lang`                                                                            | `422`, field `lang`, reason `missing`                                  |
| `Cursor=…`, `limit=…`, `__path=…`, any other name, with or without a cursor                             | `422`, reason `unknown_field`                                          |
| a valid cursor in another order, with empty segments, an encoded name, value or path                    | `308` to `/api/reviews?cursor=<c>&lang=<l>`                            |
| an invalid cursor in any spelling                                                                       | `422`, never a `308`: a forged cursor is never echoed in a `Location`  |
| the list not configured (`REVIEW_CURSOR_SECRET` or storage missing)                                     | `503 service_unavailable`; with a cursor before it is judged           |

The order of the checks: the query's shape (`422`), then, when a cursor is given, the
configuration (`503`) and its signature (`422`), then the canonical form (`308`), then the
configuration for a request without a cursor (`503`), then the read. A request without a cursor
therefore keeps the BRA-26 behaviour: a bad URL is `308` or `422` even when the list is not
configured.

Deploy note: a CDN entry cached before BRA-46 (50 items, no `nextCursor`) may be served for up to
30 minutes after the deploy; a client treats a missing `nextCursor` as `null`.

- Approved reviews only, newest first. A pending or rejected review is never in the list, in any
  language.
- `lang` is the language of the returned `text`; `translated` is `true` when that text is a
  translation of the original. A review whose translation is missing is returned in its original
  language with `translated: false`.
- `id` is a UUID, `createdAt` is RFC 3339 in UTC.
- `name` (BRA-40) is the author's name, `1`–`50` code points, identical in both languages and never
  translated. A review without a name has **no `name` key**; it is never `null` (generated type
  `name?: string`). Absent rather than `null` keeps "no name" one state, and keeps the change
  additive: a client that does not know the field still parses the item. Since BRA-42 every new
  review has a name, but reviews submitted before BRA-40, or with a blank name before BRA-42, have
  none and stay listed without it, so the field stays optional here while the request requires it.
- Render `text` and `name` as plain text, never as HTML or Markdown.

### `POST /api/reviews`

```json
{ "rating": 5, "text": "Отличный курс.", "lang": "ru", "turnstileToken": "…", "name": "Анна" }
```

| Field            | Rule                                                                      |
| ---------------- | ------------------------------------------------------------------------- |
| `rating`         | JSON integer `1`–`5`. Not `"5"`, not `5.0`, not `true`.                   |
| `text`           | string, `10`–`1000` Unicode code points after normalization (below)       |
| `lang`           | `ru` or `en`: the UI language at submit time, declared language of `text` |
| `turnstileToken` | string, `1`–`2048` characters, from the Turnstile widget                  |
| `name`           | required: string of `1`–`50` code points after normalization; not `null`  |

- Content type `application/json` (a `charset` parameter and `+json` types are accepted; the body
  is read as UTF-8 whatever the `charset` says). Any
  other type is `422` with `fields: [{"field": "body", "reason": "invalid"}]`.
- The body is at most **16 KiB**; a larger one is `422` with `reason: "too_long"` on `body`,
  before it is parsed.
- The body is **UTF-8 without a byte order mark**, and **no key appears twice** in any object, at
  any depth (BRA-20). UTF-16, UTF-32, a leading BOM, any other encoding and a repeated key (also one
  spelled with escapes, `"\u0072ating"`) are `422` with `reason: "invalid"` on `body`, before
  Turnstile. A repeated key is never resolved by taking one of the values.
- Unknown fields are rejected (`reason: "unknown_field"`).
- Length is counted in code points: `[...text].length` in JavaScript, not `text.length`. An emoji
  outside the BMP counts as one. The limits apply **after normalization**, and the stored text is
  the normalized text:
  1. line breaks become `\n`; tab, vertical tab and form feed become a space;
  2. control, invisible format (zero-width space, bidi overrides, BOM, soft hyphen, tag
     characters), surrogate and private-use characters are removed, and so are the characters
     that look blank but are letters or symbols in Unicode (BRA-43): the Hangul fillers U+3164,
     U+FFA0, U+115F, U+1160 and the Braille blank U+2800. They are removed, not turned into a
     space, so `site⠀.com` is still a link; real Hangul syllables and jamo are kept. The 66
     non-characters (U+FDD0–U+FDEF and every U+nFFFE / U+nFFFF) and the reserved
     default-ignorable code points U+2065, U+FFF0–U+FFF8, U+E0000–U+E00FF and U+E01F0–U+E0FFF
     are removed the same way (BRA-50). Unicode's stability policy fixes both sets, so they do not
     move with the Unicode version. Every other unassigned code point is **kept**: the server's
     Unicode 15.0 (below) does not know newer emoji and scripts (U+1FAE9 🫩 is Unicode 16), and
     removing every unassigned code point would delete them from a review. The variation
     selectors U+E0100–U+E01EF are assigned marks and are kept;
  3. a zero-width joiner survives only between two visible characters (emoji sequences such as
     👩‍🔬 stay intact);
  4. NFC; at most 4 combining marks in a row are kept;
  5. more than one blank line in a row becomes one blank line;
  6. leading and trailing whitespace is trimmed;
  7. the value starts at its first visible character (BRA-51): whitespace, combining marks
     (`Mn`, `Me`) and joiners before it are dropped, so ` ́Anna` becomes `Anna`, and a value with
     no visible character left becomes empty: a lone combining mark, a lone emoji variation
     selector or keycap, marks between spaces. One visible character is enough (a letter, a digit,
     an emoji, a symbol, a spacing mark, punctuation, or a code point newer than the server's
     Unicode version), so a name of one emoji is valid. A spacing mark (`Mc`) is visible and stays
     at the start. Only the start is affected: a mark after a line break or an inner space stays.
     At the limits this counts: a mark + 50 letters is a valid 50-character name (it was
     `too_long`), a mark + 9 letters is a `too_short` text and a mark + `a` a `too_short`
     translation.

  Every removal comes before NFC and the mark cap, so **one pass is a fixed point** (BRA-44):
  normalizing the result again changes nothing. The transport and the domain both normalize, by
  design (the transport needs the normalized length for the reason, the domain keeps its own
  invariant), but nothing depends on the second pass. The moderator's translation goes through the
  same function once.

  NFKC is **not** applied to the stored text (it would turn `№` into `No` and `10²` into `102`);
  it is used only inside the link check. The form should show the same counter, but the server is
  the authority: a text that looks long enough can still be `too_short` after normalization.

  **Unicode version.** Categories, NFC and the link check's NFKC come from Python's
  `unicodedata`, whose Unicode version changes only with a Python feature release (3.12 → 15.0.0,
  3.13 → 15.1.0, 3.14 → 16.0.0), never with a patch release. Python is pinned to 3.12
  (`requires-python`, `.python-version`), and
  `test_the_unicode_version_is_the_one_the_rules_were_checked_against` fails on any other
  version. An upgrade leaves the BRA-50 removals as they are and changes only code points that the
  new version assigns: a new format character is then removed, a new combining mark joins the cap
  and is dropped at the start, a new space collapses. Stored values are never normalized again, so
  only new submissions and the same-as-original check of a translation see the difference. On an
  upgrade, re-read this list, move the pin and re-run the full code-point probe (testing.md).
  `unicodedata2` would decouple the version from Python, but it is a dependency the rules do not
  need.

- **`name`** (BRA-40, required since BRA-42; generated type `name: string`). It is normalized
  like `text`, then every run of whitespace, line breaks included, becomes one space, so a name is
  always one line. Omitted, `null`, or empty after normalization (`""`, spaces, NBSP, only
  invisible characters such as a zero-width space, a joiner, a bidi control, a BOM or a lone
  surrogate, only Hangul fillers or Braille blanks, only non-characters or reserved
  default-ignorables, or combining marks with nothing to sit on) is
  `reason: "required"` on `name`. A name needs one visible character, not a letter or a digit
  (BRA-43): the Hangul fillers are letters in Unicode, so a letter rule would not catch them, and
  it would refuse a name of emoji such as `🧠`. The reason is `required` also when the key is
  absent: the other fields report an absent key as `missing`, `name` always as `required`, so the
  client needs one mapping for every blank name. Otherwise it is `50` code points at most (`too_long`), links are refused
  like in `text` (`links_not_allowed`), and anything but a string or `null` is `invalid`. A blank
  name is reported together with a bad `rating` or `text`, never instead of them. Errors name the
  field, never its value. The name is stored and shown as normalized, in both languages, and is
  never translated. The form already refuses an empty or whitespace-only name (BRA-41); one made
  only of invisible characters passes the form and is refused here (BRA-48).
- **No links** (`reason: "links_not_allowed"`): any `scheme://`, `mailto:`, `javascript:`,
  `data:type/`, `tel:+digits`, `www.`, `t.me/` and other messenger links, e-mail addresses, and
  bare domains with a known suffix (`example.com`, `пример.рф`, `site.io`), including fullwidth
  dots, `(dot)` / `[.]` spellings and Cyrillic look-alike letters. Suffixes that are also ordinary
  words (`.it`, `.so`, `.me`, `.live`, `.сайт` …) count only in lowercase, so `good.It helped`,
  `т.е.`, `e.g.`, `Node.js`, `г.Москва` and `3.5` are fine. Moderation remains the real gate;
  `example . com` with spaces is not caught.
- Success is `202 {"status": "pending"}`. The review is not visible until a moderator approves it
  in Telegram and supplies the translation (see "Moderation webhook"). The moderator is notified
  after the review is stored; a Telegram failure never changes this answer.
- The checks run cheapest first: size and content type, schema and text rules, client address,
  Turnstile, the single-use token claim, then the rate limit, then the write. Invalid input never
  reaches Cloudflare or Redis, and a failed human check never spends the rate budget.

### Turnstile

| Cloudflare answer                                                                   | API                       |
| ----------------------------------------------------------------------------------- | ------------------------- |
| `success: true` (and, when `TURNSTILE_HOSTNAMES` is set, a listed host)             | continues                 |
| `invalid-input-response`, `timeout-or-duplicate`, `missing-input-response`, no code | `403 turnstile_failed`    |
| a token already used here (claimed in Redis for 300 s)                              | `403 turnstile_failed`    |
| `success: true` for an unlisted host                                                | `403 turnstile_failed`    |
| `invalid-input-secret`, `internal-error`, `bad-request`, any unknown code           | `503 service_unavailable` |
| timeout (3 s), network error, non-200, malformed JSON                               | `503 service_unavailable` |

Only the secret and the token are sent; the visitor's IP is not. Cloudflare's own reuse detection
is eventually consistent, so the API also claims each token (its SHA-256) once in Redis: two
concurrent posts with one token store one review. Cloudflare's always-pass test secret accepts
**any** token, not only the dummy one, so test keys must never reach production (the API refuses
them there).

### Rate limits

| Window                 | Default | Variable                      |
| ---------------------- | ------- | ----------------------------- |
| per client, clock hour | 3       | `REVIEW_LIMIT_PER_HOUR`       |
| per client, UTC day    | 10      | `REVIEW_LIMIT_PER_DAY`        |
| all clients, UTC day   | 200     | `REVIEW_GLOBAL_LIMIT_PER_DAY` |

Fixed windows. Over any of them is `429 rate_limited` with `Retry-After` set to the seconds until
that window ends. A refused attempt consumes nothing, so a blocked client cannot drain the global
cap. The client is `HMAC-SHA256(CLIENT_HASH_SECRET, address)`, where the address is the **last**
value of `x-vercel-forwarded-for` (set by Vercel and not overwritten by a proxy in front of it;
`x-forwarded-for` and `x-real-ip` are not trusted), IPv6 grouped by its /64, IPv4-mapped IPv6
read as IPv4. A missing or unparsable address is `503`. The raw address is never stored or logged.
One school network shares one IPv4 address and therefore one budget.

### Failure behaviour

- Redis unreachable, slow (2 s), over its plan limit or answering something unexpected: `POST` and
  `GET` are `503` (fail closed), with `no-store`. A failure after the rate limit was taken leaves
  that attempt counted. A cached list keeps being served by the CDN while it fails
  (`stale-if-error`, see "Headers and caching").
- Missing configuration: the endpoints that need it are `503`, `/api/health` and
  `/api/openapi.json` keep working, and the missing variable names are logged at startup.
  Missing Telegram configuration does **not** affect `POST /api/reviews`: the review is stored as
  pending and only the webhook is `503`.
- **No check uses the `Origin` header.** The site sends `Referrer-Policy: no-referrer`, so a
  same-origin `POST` carries `Origin: null`.

## Moderation webhook (BRA-7)

`POST /api/telegram/webhook` is called by Telegram only. It is **not part of the public
contract**: excluded from `openapi.json` and from the generated frontend types, and the site never
calls it. It is listed here so its answers are documented.

| Request                                                    | Answer                                                       |
| ---------------------------------------------------------- | ------------------------------------------------------------ |
| any, while a `TELEGRAM_*` variable or the store is missing | `503 service_unavailable`                                    |
| `X-Telegram-Bot-Api-Secret-Token` missing or wrong         | `404 not_found`, identical to an unknown path; no Redis call |
| body over 64 KiB                                           | `422 validation_failed` (`body`, `too_long`), before parsing |
| right secret: any update, handled, ignored or failed       | `200`, empty body                                            |
| `GET` / `HEAD`                                             | `405`, `Allow: POST`                                         |

- It is exempt from Turnstile and the rate limit; the secret and the moderator allowlist
  authenticate it (decision BRA-7, recorded in `CLAUDE.md`).
- When the store fails on a button tap, the answer is still `200`; the moderator gets a short notice
  as the callback answer and as a chat message (BRA-37).
- Approval stores the moderator's translation into the other language and publishes the review:
  `GET /api/reviews?lang=<original>` returns the original with `translated: false`, the other
  language returns the translation with `translated: true`. Only the text is translated; the
  `name` is returned unchanged in both languages. The public shapes do not change.
- A rejected review is never listed; its content, the name included, is deleted (a status-only
  tombstone stays for 30 days).
- The flow, the allowlist and the idempotency rules are in
  [`engineering-guide.md`](engineering-guide.md) → "Moderation through Telegram".

## Visit counter (BRA-8)

### `POST /api/visit`

The site calls it once per page load, from JavaScript, and ignores the answer. No body (any body
up to 16 KiB is ignored), no query, no cookie, no Turnstile: the visit counter is exempt from the
human check (decision BRA-8, recorded in `CLAUDE.md`). Its protection is the two per-address caps
below and the filters.

| Request                                                                                    | Answer                     |
| ------------------------------------------------------------------------------------------ | -------------------------- |
| counted, or the same visitor already counted today                                         | `204`                      |
| `User-Agent` missing or blank                                                              | `204`, not counted         |
| `User-Agent` of a crawler (`…bot/`, `…bot;`, `…bot-`, spider, crawl, headless, lighthouse) | `204`, not counted         |
| `Sec-Fetch-Site` present and not `same-origin`                                             | `204`, not counted         |
| over a per-address cap (below)                                                             | `429` + `Retry-After`      |
| Redis unreachable, over its plan limit, or slower than 2 s (BRA-28, fail-open)             | `204`, not counted         |
| no usable client address, missing configuration, any other Redis error or a wrong answer   | `503`                      |
| body over 16 KiB                                                                           | `422` (`body`, `too_long`) |
| `GET`, `HEAD`, `OPTIONS`                                                                   | `405`, `Allow: POST`       |

- Every answer is `Cache-Control: no-store`. The frontend never retries and never shows an error.
- A skipped request never reaches Redis. A missing `Sec-Fetch-Site` (an old browser, curl) is
  counted; a browser sends it on every `fetch`, so another site cannot make its visitors' browsers
  count here.
- The visitor is `HMAC(daily salt, address group ‖ User-Agent)`; the address group is the one the
  review rate limit uses (IPv6 by /64). Only the first 512 characters of the `User-Agent` count.
  Identical browsers behind one address (a classroom of managed PCs) are one visitor.

| Cap, per address, per clock hour | Default | Variable                       | Over it                            |
| -------------------------------- | ------- | ------------------------------ | ---------------------------------- |
| requests                         | 900     | `VISIT_REQUEST_LIMIT_PER_HOUR` | `429`, checked first, 2 commands   |
| new visitors added               | 120     | `VISIT_VISITOR_LIMIT_PER_HOUR` | `429`, nothing counted, 2 commands |

Each cap is at most 1,000,000; a larger value fails at startup. Repeats spend the request cap,
never the visitor cap. A class of 30 pupils loading 20 pages each in one hour is 600 requests and
at most 30 visitors: never limited. Over a cap, later page loads of that hour are not counted; the
page itself is unaffected. `Retry-After` is the seconds until the hour ends.

### `GET /api/stats`

`{"today": n, "total": n}`, non-negative integers, `total ≥ today`.

- `today` is the number of unique visitors of the current **UTC** day (it resets at 03:00 Moscow
  time). `total` is the **sum of daily unique visitors** since the counter started: the daily salt
  rotates, so a returning visitor counts again on a new day. Label it accordingly ("visits", not
  "unique people").
- Both are HyperLogLog estimates, about ±0.8% each day.
- Cached `public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400` (BRA-28):
  **the footer numbers can be up to about 30 minutes old**, and `today` can still show the
  previous day's number for that long after midnight UTC. `total` never drops at midnight. While
  Redis fails, the CDN may keep serving the last numbers for up to a day.
- Any query parameter is `422 unknown_field`, so a query cannot be used to bust the cache. A query
  string with no parameter at all (`/api/stats?&`) and a percent-encoded path (`/api/stat%73`) are
  `308` to `/api/stats`. Missing storage
  configuration or a Redis failure is `503`, never cached (`no-store`).

## Questions for the psychologist (BRA-58)

### `POST /api/questions`

Forwards one question to the team's Telegram group (`TELEGRAM_MODERATION_CHAT_ID`). The question is
not stored and not moderated, and it never appears on the site.

```json
{
  "text": "Как справиться с тревогой?",
  "turnstileToken": "…",
  "name": "Анна",
  "contact": "@anna_k"
}
```

| Field            | Rule                                                                                        |
| ---------------- | ------------------------------------------------------------------------------------------- |
| `text`           | required string, `10`–`1000` code points after the normalization of a review text; no links |
| `turnstileToken` | required string, `1`–`2048` characters, from the Turnstile widget                           |
| `name`           | **optional** (generated type `name?: string \| null`), at most `50` code points; no links   |
| `contact`        | **optional** (generated type `contact?: string \| null`), a Telegram handle or an email     |

- The body rules are the ones of `POST /api/reviews`: UTF-8 JSON without a byte order mark or a
  repeated key, at most 16 KiB, no unknown field, the same normalization and link check.
- **No name is an anonymous question, never an error**: `name` omitted, `null`, `""`, or with
  nothing visible after normalization (spaces, zero-width characters, Hangul fillers, a lone
  combining mark, 60 fillers). The reason `required` is never returned here. A visible name is
  normalized like an author name and reported as `too_long`, `links_not_allowed` or `invalid`.
  The schema has no `minLength`, because an empty name is accepted.
- **`contact`** (BRA-62) is how the team can reply. Omitted, `null`, `""`, or with nothing visible after
  the normalization of a name, it means no contact, never an error. Otherwise the normalized value must
  be one of two formats, ASCII only, kept in the case it was typed:
  - a **Telegram handle**: `@` and 5–32 of `[A-Za-z0-9_]`. Without the `@` it is refused. Telegram's
    stricter rules (the first letter, a trailing underscore) are not checked: whether a handle exists
    cannot be verified here.
  - an **email address** of at most 254 characters: one `@`; before it 1–64 letters, digits or
    `._%+-`, with no dot at either end or doubled; after it a domain with at least one dot, labels of
    1–63 letters, digits or hyphens without a hyphen at either end, and a last label of 2–63 letters.
    No quoted local part, comment, IP address, Unicode domain (`почта.рф`) or punycode last label
    (`xn--p1ai`).

  **A phone number is not accepted** (`invalid`): it is more private, hard to validate and not asked for.
  **Any character outside ASCII left after normalization is `invalid`**, and no character is turned into
  ASCII on the way: fullwidth (`＠anna_k`) and Cyrillic look-alikes, the long s `ſ` and the dotless `ı`
  are refused. So are the three characters that Unicode's NFC would itself turn into ASCII, among them the
  Kelvin sign U+212A (not accepted as `K`).

  The reasons on `contact`, the first that applies:

  | Reason              | When                                                                |
  | ------------------- | ------------------------------------------------------------------- |
  | `invalid`           | not a string or `null`                                              |
  | `too_long`          | more than 254 code points, whatever the content                     |
  | `invalid`           | a character outside ASCII, also in something that looks like a link |
  | `links_not_allowed` | neither format, and the link check finds a link or a domain in it   |
  | `invalid`           | anything else: `@abcd`, `anna_k`, a phone number, `a@b`             |

  An address is checked as an email first, so `anna@mail.ru` is accepted although it is a link in a
  `name` or a `text`. A **mistyped** address on a known domain (`anna..k@mail.ru`, `a@@b.ru`) is
  therefore `links_not_allowed`, not `invalid`: word both messages as "enter @handle or an email".

- **The contact is personal data.** It is sent to the team's Telegram group with the question and kept
  nowhere else: not in Redis, not in a log, not in an error body.
- `lang` and `rating` do not exist here; sending them is `unknown_field`.
- Success is `202 {"status": "delivered"}`, sent only **after Telegram accepted the message**. An
  undelivered question is never `202`.

| Request                                                               | Answer                                                 |
| --------------------------------------------------------------------- | ------------------------------------------------------ |
| delivered, whether or not it could be counted                         | `202 {"status": "delivered"}`                          |
| invalid body or field                                                 | `422`, before Turnstile                                |
| Turnstile token invalid, expired or already used                      | `403 turnstile_failed`                                 |
| the hourly cap of the whole site is reached                           | `429 rate_limited` with `Retry-After`; nothing is sent |
| Telegram refuses, answers badly, cannot be reached or times out (3 s) | `503`; not counted, and the cap is not spent           |
| Redis or Cloudflare cannot answer before the send                     | `503`; nothing is sent                                 |
| configuration missing (a preview or local run without Telegram)       | `503` for a valid body; an invalid one is still `422`  |

- **The cap is global, not per client** (the customer's decision): at most
  `QUESTION_GLOBAL_LIMIT_PER_HOUR` delivered questions (default 60, `1`–`1200`) per clock hour from
  everybody together, so one address can use it up for everyone. `Retry-After` is the seconds until
  the hour ends. The client address is neither read nor hashed.
- **Two different `429`s reach the client.** This one is the API's envelope with
  `code: "rate_limited"` and `Retry-After`. The Vercel Firewall's is plain text without
  `Retry-After` (see "Endpoints"). Treat any `429` as "try later" and do not rely on its body.
- **Every attempt needs a fresh token.** The token is spent before the cap and the send, so after a
  `403`, `429` or `503` the form resets the widget and keeps the text.
- **A `503` can, rarely, follow a delivered message**: when Telegram accepts it but its answer is
  lost or late. A retry then posts the question twice. Telegram has no idempotency key and the
  question is not stored, not even as a hash, so this is accepted.

**The message in the group** is plain text. The `Контакт:` block appears only when a contact was given:

```
Вопрос психологу
Имя:
│ Анна
Контакт:
│ @anna_k

Как справиться с тревогой?
```

### `GET /api/questions/stats`

`{"total": n}`, a non-negative integer: the questions delivered since the counter started. No
other data.

- Incremented only after Telegram accepted a message, never for a failed delivery. If the increment
  itself fails the visitor still gets `202`, so the total can be slightly low, never high.
- Cached exactly like `GET /api/stats`, so it can be **up to about 30 minutes old**, and up to a day
  while Redis fails. After a `202` the page can add one to the number it shows; a refetch will
  usually return the old one.
- Any query parameter is `422 unknown_field`; `?&` and a percent-encoded path
  (`/api/questions%2Fstats`) are `308`; a Redis failure, a damaged value or missing storage
  configuration is `503` with `no-store`. It does not need Telegram or Turnstile.

## Canonical query form (BRA-26, BRA-46)

The CDN keys the three cached `GET`s on the raw URL, so each spelling of one request would be its
own cache entry and its own Redis read. Each endpoint therefore answers `200` for exactly **one**
URL: its path spelled without any percent-encoding (BRA-33) and one query form:

| Endpoint                   | Canonical query                                                                                            |
| -------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `GET /api/reviews`         | first page: `lang=ru` or `lang=en`; later pages: `cursor=<c>&lang=<l>` in that order (BRA-46); no encoding |
| `GET /api/stats`           | none (no `?`)                                                                                              |
| `GET /api/questions/stats` | none (no `?`)                                                                                              |

The rule: a query that **was answered `200`** before BRA-26 but is not canonical now gets `308`;
a query that **was `422`** stays `422`. Nothing new is accepted. The one deliberate exception is
BRA-31: it removed `limit`, so every `limit` form is now `422 unknown_field`, including the ones
that were `200` (`lang=ru&limit=5`) or `308` (`lang=ru&limit=50`). A redirect to `?lang=ru` would
have changed what the request meant, and the `422` costs no Redis call either.

| Case                                                  | Example                                                            | Answer                                                               | Why                                                            |
| ----------------------------------------------------- | ------------------------------------------------------------------ | -------------------------------------------------------------------- | -------------------------------------------------------------- |
| percent-encoded path, any letter (BRA-33)             | `/api/%72eviews?lang=ru`, `/api/stat%73`, `/api%2Freviews?lang=en` | `308` → `/api/reviews?lang=ru`, `/api/stats`, `/api/reviews?lang=en` | decodes to the same route; judged on the raw path              |
| percent-encoded name or value, any hex case           | `lang=r%75`, `%6Cang=ru`, `l%61ng=en`                              | `308` → `?lang=ru` / `?lang=en`                                      | decodes to exactly one meaning                                 |
| empty segments                                        | `?lang=ru&`, `?&lang=ru`, stats `?&`                               | `308` → canonical                                                    | same meaning                                                   |
| other letter case                                     | `lang=RU`, `LANG=ru`, `Limit=5`                                    | `422` (`invalid` / `unknown_field`)                                  | redirecting would accept new input; a 422 is not cached either |
| a parameter twice                                     | `lang=ru&lang=ru`, `lang=ru&l%61ng=en`                             | `422` (`invalid`)                                                    | may be ambiguous                                               |
| unknown parameter, `__path` and `__api_path` included | `x=1`, `__path=reviews`, `__api_path=x`                            | `422` (`unknown_field`)                                              | never dropped silently (BRA-27); ordinary names since BRA-33   |
| the removed `limit`, any value (BRA-31)               | `limit=5`, `limit=50`, `limit=`                                    | `422` (`unknown_field`)                                              | no longer in the contract                                      |
| empty or invalid value                                | `lang=`, `lang=de`, `lang`                                         | `422` (`invalid`)                                                    | invalid                                                        |
| valid cursor, lang first (BRA-46)                     | `lang=ru&cursor=<c>`                                               | `308` → `?cursor=<c>&lang=ru`                                        | same meaning; the canonical order is alphabetical              |
| valid cursor, encoded letter, name or path (BRA-46)   | `cursor=%41…`, `c%75rsor=<c>`, `/api/%72eviews?cursor=<c>&lang=ru` | `308` → `?cursor=<c>&lang=ru`                                        | decodes to exactly one meaning                                 |
| invalid cursor in any spelling (BRA-46)               | `lang=ru&cursor=AAAA…`, `cursor=` , `cursor`, `Cursor=<c>`         | `422` (`invalid` / `unknown_field`)                                  | judged before the redirect; a forged value is never echoed     |

- The query is validated first: a percent-encoded path with an invalid query
  (`/api/%72eviews?lang=RU`) is the normal `422`, never a redirect. A valid one gets a **single**
  `308` straight to the canonical path and query (`/api/%72eviews?l%61ng=r%75` →
  `/api/reviews?lang=ru`).
- The `308` has an empty body, `Location` with the relative canonical URL (built from the
  route, never from the request), `Cache-Control: no-store`, and is answered **before any Redis
  call**. `HEAD` gets the same. It is `no-store` because the CDN caches `308`, and a cached
  redirect would be a second entry for the same request.
- The canonical URL uses only `[a-z/]` in its path, `[a-z0-9=&]` in its query apart from the
  cursor value, and the parameters in alphabetical order (`cursor` before `lang`, BRA-46), so no
  layer that encodes or sorts it can turn it into another redirect. The cursor value adds
  `[A-Z_-]`: all RFC 3986 unreserved characters, which no conforming layer percent-encodes, and
  base64url is case-sensitive, so a layer that changed the case would get a `422`, not a loop.
  The `Location` of a cursor redirect carries the cursor only after its signature has been checked.
  It never contains a `%`, so the path check can never redirect a canonical URL to itself, whatever
  the runtime puts into `raw_path`.
- A client should send the canonical form directly; a `308` costs one extra round trip.
- Not verifiable inside the function: whether Vercel's CDN normalizes encoding or order before
  its cache lookup, and `/api/stats?` (a bare `?`), which reaches the function as no query at all.

## Errors

Every error, including `404`, `405`, validation, and unhandled exceptions, has one shape:

```json
{
  "error": {
    "code": "validation_failed",
    "message": "The request is invalid",
    "fields": [{ "field": "text", "message": "This value is too short", "reason": "too_short" }]
  }
}
```

`fields` appears only on `validation_failed`, at most 20 entries. `field` is the request key the
entry refers to (`rating`, `text`, `lang`, `turnstileToken`, `body` for the body as a
whole, or the unknown key itself, truncated to 64 characters). In an echoed name every character
that is not printable is replaced by U+FFFD `�` (BRA-20): control characters, format characters
such as bidi overrides and zero-width characters, separators other than the plain space, surrogates
and private-use characters, as Python's `str.isprintable()` defines them. `limit%00` is echoed as
`limit�`. Letters of any script, digits, symbols, emoji and the space are echoed as sent.

| Code                  | Status | When                                                                                                          |
| --------------------- | ------ | ------------------------------------------------------------------------------------------------------------- |
| `validation_failed`   | 422    | body, query or content type does not match the schema                                                         |
| `turnstile_failed`    | 403    | the Turnstile token is invalid, expired or already used                                                       |
| `rate_limited`        | 429    | over a limit; `Retry-After` gives the seconds to wait                                                         |
| `not_found`           | 404    | no route at this path                                                                                         |
| `method_not_allowed`  | 405    | the path exists, the method does not; `Allow` lists the methods                                               |
| `service_unavailable` | 503    | Redis or Cloudflare cannot answer, a question could not be delivered to Telegram, or configuration is missing |
| `not_implemented`     | 501    | a planned endpoint before its ticket lands (none today)                                                       |
| `internal`            | 500    | anything unexpected                                                                                           |

| Field `reason`      | Meaning                                                                                  |
| ------------------- | ---------------------------------------------------------------------------------------- |
| `missing`           | the body, or a required field other than `name`, is absent                               |
| `invalid`           | wrong type, value outside the enum or range, a `contact` of neither format               |
| `too_short`         | below the minimum length                                                                 |
| `too_long`          | above the maximum length                                                                 |
| `links_not_allowed` | the text, name or contact contains a link                                                |
| `unknown_field`     | a field the contract does not declare                                                    |
| `required`          | the `name` of a review absent, `null` or blank after normalization; never for a question |

- The client maps `code` and `reason` to translated messages and **never renders `message`**,
  which is English and exists for logs and curl.
- No error contains a stack trace, a submitted value, a Redis or provider message, or a secret.
- Codes and reasons are stable. A new one is a contract change.

## Headers and caching

| Response                                         | `Cache-Control`                                                               |
| ------------------------------------------------ | ----------------------------------------------------------------------------- |
| `GET /api/reviews` `200`, first page (no cursor) | `public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800`     |
| `GET /api/reviews` `200`, a page after a cursor  | `public, s-maxage=86400, stale-while-revalidate=86400, stale-if-error=604800` |
| `GET /api/stats` `200`                           | `public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400`      |
| `GET /api/questions/stats` `200`                 | the same as `GET /api/stats`                                                  |
| the canonical-query `308`                        | `no-store`                                                                    |
| everything else, every error                     | `no-store`                                                                    |

These are the headers the function sends. Vercel's CDN consumes the shared-cache directives and
forwards only `Cache-Control: public` to the browser (observed in production with Vercel Services),
so a browser does not cache the list or the stats by itself and every page load asks the CDN. The
CDN does cache `GET`: `x-vercel-cache: HIT` with an `age` that grows up to `s-maxage`. A `HEAD`
request is not served from the `GET`'s entry: Vercel caches it separately (production, BRA-45;
during BRA-33 every `HEAD` was `MISS`, `age: 0`), so check the caching of a `GET` with `GET`
(`curl -s -o /dev/null -D -`), not `curl -I`.

### `HEAD` (BRA-38)

Vercel never serves `HEAD` from the `GET` cache entry. When BRA-38 was made it did not cache `HEAD`
at all (production, BRA-33: `MISS`, `age: 0`, three times in a row right after a `GET` `HIT`); on
production now (BRA-45) the list and the visit stats answer `HEAD` from a separate entry (`HIT` or `STALE`,
with its own `age`), while `HEAD /api/health` stays `MISS`. A `HEAD` that reaches the function on
`/api/reviews`, `/api/stats` or `/api/questions/stats` costs **0 Redis commands**, whatever the query:

| Request                                                                                                   | `GET`                                       | `HEAD`                                                                          |
| --------------------------------------------------------------------------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------------------- |
| canonical (`/api/reviews?lang=ru`, `?lang=en`, `?cursor=<c>&lang=<l>` with a signed cursor, `/api/stats`) | `200`, JSON, cache policy, `Content-Length` | `200`, the same headers **without `Content-Length`**, empty body, no store read |
| non-canonical query or `%` in the path (`lang=r%75`, `/api/stat%73`)                                      | `308` to the canonical URL, `no-store`      | the same, empty body                                                            |
| invalid query (`lang=de`, repeated, unknown, a forged or malformed cursor, any query on stats)            | `422` envelope, `no-store`                  | the same status and headers, empty body                                         |
| unknown path, trailing slash, wrong method                                                                | `404` / `405`                               | the same, empty body                                                            |
| configuration missing                                                                                     | `503`, `no-store`                           | the same, empty body                                                            |
| Redis down                                                                                                | `503`, `no-store`                           | **`200`** with the cache policy, empty body                                     |

- The query is validated, and a non-canonical URL redirected, exactly as for `GET`: the
  `HEAD` answer is decided only after every check has passed, and only the store read is skipped.
- **`Content-Length` is omitted** on the three cached `200`s. RFC 9110 §8.6 forbids a value that
  differs from the length the `GET` would send, and that length (the list, the digits of the
  counts) is only known after the read; `0` would be wrong. §9.3.2 allows omitting a field whose
  value is determined only while generating the content. Every other `HEAD` keeps the exact
  `Content-Length` of its `GET`.
- **Redis down is the one deliberate difference.** `HEAD` reports the resource and its headers,
  not the store's health; through the CDN a `GET` hides an outage behind `stale-if-error` as well.
- **Monitors must not use `HEAD` on a cached read to watch Redis**: they answer
  `200` during an outage. Use `GET /api/health` to watch that the function is up; it never touches
  Redis either, so watch the store itself in the Upstash console. There is no endpoint that
  reports Redis health, on purpose: a probe that reads the store would spend the command budget.
- `HEAD` is not declared in `openapi.json` (FastAPI never declares it for a `GET` route); this
  section is its contract.

The lifetimes (BRA-28) follow from how often the data changes and from the Redis budget:

- **Freshness.** A review approved now that lands on the first page is visible to every visitor
  within **`s-maxage` + `stale-while-revalidate` = 30 minutes** at most, usually within 15 plus
  the time to the next request. A moderator decides every review by hand, so it already waits much
  longer than that. The stats are at most 30 minutes old in the same way.
- **Pages after a cursor (BRA-46) are cached for a day** (`s-maxage=86400`,
  `stale-while-revalidate=86400`). A page is cut from an absolute position, so it changes only
  when a review older than its cursor is approved (moderation late on an old submission) or a
  review is removed by hand. The trade-off, accepted: **a late-approved review that lands below
  the first page can take up to 2 days to show up there**, and an **urgent takedown of an approved
  review needs a manual purge of the CDN cache** (Vercel dashboard → the project's caches; not
  verified on Hobby), or it stays on its cached page for up to 2 days (7 with `stale-if-error`).
  Why a day and not 15 minutes: every page of every language is its own cache key, and with 15
  minutes the worst case at 1,000 approved reviews is about 1.9M Redis commands a month from one
  region; with a day it is about 40K. The numbers are in `engineering-guide.md` → "Cache keys".
- **Cost.** Each cache key revalidates at most once per `s-maxage` per CDN region: at most 96 a
  day per language (192 for both) and 96 for the stats, against 1,440 and 288 before. The Redis
  and bandwidth arithmetic is in `engineering-guide.md` → "Command budget".
- **Outages.** `stale-if-error` lets the CDN serve the last good list for up to 7 days and the
  last numbers for 1 day instead of an error; no approval can happen while Redis fails, so a stale
  list is the true list. Vercel documents it for Functions; that it covers a `503` (Vercel names a
  500 as its example) is not verified.
- **Rejected: invalidating the CDN after each approval.** It is possible on Hobby through
  `POST /v1/edge-cache/invalidate-by-tags` with a `Vercel-Cache-Tag` header on the list, but only
  with a Vercel access token in the function's environment. The docs show tokens scoped to an
  account or team, not to one endpoint, so a leaked function environment would hand over the
  account. There is no Python `invalidateByTag`, and it cannot be checked until the monorepo deploy
  is wired.
- **Cache keys** (BRA-31, BRA-46): two first pages (`?lang=ru`, `?lang=en`), one key per signed
  cursor and language for the later pages, and one for the stats. Only the server can sign a
  cursor, and it signs only the positions of approved reviews, so the later pages are bounded by
  the approved reviews × 2 languages. `GET /api/questions/stats` is one more key. Every other spelling is `308`, `404` or `422`, all
  `no-store`. The URL variants, what the function
  answers for each, what production showed and the known gaps are in `engineering-guide.md` → "Cache
  keys". `HEAD` is cached apart from `GET` and costs no Redis command in the function ("`HEAD`
  (BRA-38)").

Every API response also carries `X-Content-Type-Options: nosniff`, and the site-wide security
headers from `next.config.ts` apply to `/api/*` like any other path. The CSP is not loosened for
the API.

## Routing

On Vercel, `vercel.json` (Vercel Services) sends `/api` and `/api/*` straight to the FastAPI app in
`apps/backend/api/index.py` with the original path and query, and adds no parameter
(https://vercel.com/docs/services/routing); Next.js never sees them. The app routes the path it
receives (`scope["path"]`, decoded by uvicorn) and nothing else:

- every path outside the table in "Endpoints" is `404` in the error envelope with `no-store`,
  including the former function URLs `/api/index` and `/api/index.py`, whatever their query;
- `__path` and `__api_path` are ordinary parameter names (BRA-33): `422 unknown_field` on the
  cached `GET`s, like any unknown parameter, never stripped. The middleware that once stripped them
  for the Next.js rewrite (`/api/index?__path=…`) was removed: under Services it only let clients
  create extra cacheable copies of the list (`engineering-guide.md` → "Routing `/api/*` to one
  app");
- a percent-encoded spelling of a cached path is `308` to the canonical URL (see "Canonical query
  form"); on any other route it is routed as its decoded path (`GET /api/healt%68` is the health
  check, `POST /api/%72eviews` a review submission), neither of which is cacheable.

The `vercel.json` source does not match another letter case: `/API/reviews` never reaches the
function and gets Next's HTML 404, not the error envelope (accepted in BRA-20; see
`engineering-guide.md` → "Cache keys"). `/api/Reviews` reaches it and is `404`. A client sends the
lowercase paths of this file.

`API_REWRITES` in `apps/web/src/shared/config/routes.ts` (the old `/api/index?__path=` rewrites)
no longer reach any function: on Vercel Next.js never sees `/api/*`, under `pnpm dev` the local
proxy replaces them, and under `next start` they point at a function that does not exist. They are
left for a frontend ticket.

## Interactive docs

`/api/docs` (Swagger UI) loads its assets from a CDN that the CSP blocks, so it is **not served
on any deployed environment**. It is enabled only by `API_DOCS_ENABLED=true`, which `make run`
sets, and it is refused whenever `VERCEL` is set, whatever the flag says. Locally:
`http://127.0.0.1:8000/api/docs`. `/api/openapi.json` is served everywhere.

## Local development

`make run` serves the API on `http://127.0.0.1:8000` with the in-memory store
(`STORAGE_BACKEND=memory`), the socket address as the client (`CLIENT_IP_SOURCE=peer`),
Cloudflare's always-pass test secret, the replay guard off and a fresh random
`CLIENT_HASH_SECRET` per run; each can be overridden from the shell. Use the test site key
`1x00000000000000000000AA` in the widget; it yields `XXXX.DUMMY.TOKEN.XXXX`. Under `pnpm dev` (and only there:
`next dev` with `NODE_ENV=development`), Next proxies `/api/*` to that address, so the site calls
`/api/...` same-origin exactly as it will in production. Without `make run`, those calls fail.
`POST /api/questions` answers `503` there until `TELEGRAM_BOT_TOKEN` and `TELEGRAM_MODERATION_CHAT_ID`
of a separate test bot and test group are set in the shell.

## Rules for changing the contract

- An endpoint, field, status, error code or reason changes in the FastAPI models, in
  `openapi.json` (`make openapi`), in the generated types (`pnpm api:generate`) **and** in this
  file, in the same commit.
- A pending review is never visible through any public endpoint.
- Breaking changes are announced in the Jira ticket before they ship, never silently.
