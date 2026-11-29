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
| `GET`  | `/api/reviews`          | implemented                     | BRA-6  | `200 ReviewList`               | 308, 422, 503, 500      |
| `POST` | `/api/reviews`          | implemented                     | BRA-6  | `202 {"status": "pending"}`    | 403, 422, 429, 503, 500 |
| `POST` | `/api/visit`            | implemented                     | BRA-8  | `204`, no body                 | 422, 429, 503, 500      |
| `GET`  | `/api/stats`            | implemented                     | BRA-8  | `200 {"today": n, "total": n}` | 308, 422, 503, 500      |
| `GET`  | `/api/openapi.json`     | implemented                     | BRA-6  | the schema                     | 405                     |
| `POST` | `/api/telegram/webhook` | implemented (not in the schema) | BRA-7  | empty `200`                    | 404, 405, 422, 503      |

Every `GET` also answers `HEAD` with the same status and headers and an empty body. Any other
path under `/api` is `404 not_found`; a known path with the wrong method is
`405 method_not_allowed` with an `Allow` header listing the methods it accepts (`HEAD` included
wherever `GET` is). Trailing slashes are not redirected: `/api/health/` is `404`. The path is
matched before the body is read, so an unknown path or a wrong method is `404` / `405` whatever the
size of the body (BRA-20).

## Reviews

### `GET /api/reviews?lang=ru|en`

| Parameter | Required | Values                              |
| --------- | -------- | ----------------------------------- |
| `lang`    | yes      | `ru`, `en` — the language to return |

There is no page size parameter (BRA-31): the answer is always the **50** newest approved reviews,
fewer when fewer are approved (`maxItems: 50` in the schema). A client that shows fewer cuts the
list itself. That keeps the list at two cache keys, one per language; a `limit` would make each
value its own CDN entry and its own Redis read.

An unknown parameter, `limit` included, is `422 unknown_field`, and any parameter given twice is
`422 invalid`: a query the contract does not describe cannot be used to bust the cache. A valid
query written in any but its canonical form is `308` to the canonical URL; see "Canonical query
form". The client sends exactly `?lang=ru` or `?lang=en`.

```json
{
  "items": [
    {
      "id": "0b6f7c1e-4a3d-4f2e-9c8b-7a6d5e4f3a21",
      "rating": 5,
      "text": "Отличный курс.",
      "lang": "ru",
      "translated": false,
      "createdAt": "2026-11-28T09:15:00Z"
    }
  ]
}
```

- Approved reviews only, newest first. A pending or rejected review is never in the list, in any
  language.
- `lang` is the language of the returned `text`; `translated` is `true` when that text is a
  translation of the original. A review whose translation is missing is returned in its original
  language with `translated: false`.
- `id` is a UUID, `createdAt` is RFC 3339 in UTC.
- The list is wrapped in `items` so a cursor can be added later without a breaking change.
- Render `text` as plain text, never as HTML or Markdown.

### `POST /api/reviews`

```json
{ "rating": 5, "text": "Отличный курс.", "lang": "ru", "turnstileToken": "…" }
```

| Field            | Rule                                                                      |
| ---------------- | ------------------------------------------------------------------------- |
| `rating`         | JSON integer `1`–`5`. Not `"5"`, not `5.0`, not `true`.                   |
| `text`           | string, `10`–`1000` Unicode code points after normalization (below)       |
| `lang`           | `ru` or `en`: the UI language at submit time, declared language of `text` |
| `turnstileToken` | string, `1`–`2048` characters, from the Turnstile widget                  |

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
     characters), surrogate and private-use characters are removed;
  3. NFC; at most 4 combining marks in a row are kept;
  4. a zero-width joiner survives only between two visible characters (emoji sequences such as
     👩‍🔬 stay intact);
  5. more than one blank line in a row becomes one blank line;
  6. leading and trailing whitespace is trimmed.

  NFKC is **not** applied to the stored text (it would turn `№` into `No` and `10²` into `102`);
  it is used only inside the link check. The form should show the same counter, but the server is
  the authority: a text that looks long enough can still be `too_short` after normalization.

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
- Approval stores the moderator's translation into the other language and publishes the review:
  `GET /api/reviews?lang=<original>` returns the original with `translated: false`, the other
  language returns the translation with `translated: true`. The public shapes do not change.
- A rejected review is never listed; its content is deleted (a status-only tombstone stays for
  30 days).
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
  string with no parameter at all (`/api/stats?&`) is `308` to `/api/stats`. Missing storage
  configuration or a Redis failure is `503`, never cached (`no-store`).

## Canonical query form (BRA-26)

The CDN keys the two cached `GET`s on the raw URL, so each spelling of one request would be its
own cache entry and its own Redis read. Each endpoint therefore answers `200` for exactly **one**
query form:

| Endpoint           | Canonical query                                      |
| ------------------ | ---------------------------------------------------- |
| `GET /api/reviews` | `lang=ru` or `lang=en`; plain lowercase, no encoding |
| `GET /api/stats`   | none (no `?`)                                        |

The rule: a query that **was answered `200`** before BRA-26 but is not canonical now gets `308`;
a query that **was `422`** stays `422`. Nothing new is accepted. The one deliberate exception is
BRA-31: it removed `limit`, so every `limit` form is now `422 unknown_field`, including the ones
that were `200` (`lang=ru&limit=5`) or `308` (`lang=ru&limit=50`). A redirect to `?lang=ru` would
have changed what the request meant, and the `422` costs no Redis call either.

| Case                                        | Example                                | Answer                              | Why                                                            |
| ------------------------------------------- | -------------------------------------- | ----------------------------------- | -------------------------------------------------------------- |
| percent-encoded name or value, any hex case | `lang=r%75`, `%6Cang=ru`, `l%61ng=en`  | `308` → `?lang=ru` / `?lang=en`     | decodes to exactly one meaning                                 |
| empty segments                              | `?lang=ru&`, `?&lang=ru`, stats `?&`   | `308` → canonical                   | same meaning                                                   |
| other letter case                           | `lang=RU`, `LANG=ru`, `Limit=5`        | `422` (`invalid` / `unknown_field`) | redirecting would accept new input; a 422 is not cached either |
| a parameter twice                           | `lang=ru&lang=ru`, `lang=ru&l%61ng=en` | `422` (`invalid`)                   | may be ambiguous                                               |
| unknown or leftover reserved parameter      | `x=1`, `__path=x`, `__api_path=x`      | `422` (`unknown_field`)             | never dropped silently (BRA-27)                                |
| the removed `limit`, any value (BRA-31)     | `limit=5`, `limit=50`, `limit=`        | `422` (`unknown_field`)             | no longer in the contract                                      |
| empty or invalid value                      | `lang=`, `lang=de`, `lang`             | `422` (`invalid`)                   | invalid                                                        |

- The `308` has an empty body, `Location` with the relative canonical URL (built from the
  route, never from the request), `Cache-Control: no-store`, and is answered **before any Redis
  call**. `HEAD` gets the same. It is `no-store` because the CDN caches `308`, and a cached
  redirect would be a second entry for the same request.
- The canonical URL uses only `[a-z0-9=&]` and the parameters in alphabetical order, so no
  layer that encodes or sorts the query can turn it into another redirect.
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

| Code                  | Status | When                                                            |
| --------------------- | ------ | --------------------------------------------------------------- |
| `validation_failed`   | 422    | body, query or content type does not match the schema           |
| `turnstile_failed`    | 403    | the Turnstile token is invalid, expired or already used         |
| `rate_limited`        | 429    | over a limit; `Retry-After` gives the seconds to wait           |
| `not_found`           | 404    | no route at this path                                           |
| `method_not_allowed`  | 405    | the path exists, the method does not; `Allow` lists the methods |
| `service_unavailable` | 503    | Redis or Cloudflare cannot answer, or configuration is missing  |
| `not_implemented`     | 501    | a planned endpoint before its ticket lands (none today)         |
| `internal`            | 500    | anything unexpected                                             |

| Field `reason`      | Meaning                                     |
| ------------------- | ------------------------------------------- |
| `missing`           | a required field or the body is absent      |
| `invalid`           | wrong type, value outside the enum or range |
| `too_short`         | below the minimum length                    |
| `too_long`          | above the maximum length                    |
| `links_not_allowed` | the text contains a link                    |
| `unknown_field`     | a field the contract does not declare       |

- The client maps `code` and `reason` to translated messages and **never renders `message`**,
  which is English and exists for logs and curl.
- No error contains a stack trace, a submitted value, a Redis or provider message, or a secret.
- Codes and reasons are stable. A new one is a contract change.

## Headers and caching

| Response                     | `Cache-Control`                                                           |
| ---------------------------- | ------------------------------------------------------------------------- |
| `GET /api/reviews` `200`     | `public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800` |
| `GET /api/stats` `200`       | `public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400`  |
| the canonical-query `308`    | `no-store`                                                                |
| everything else, every error | `no-store`                                                                |

These are the headers the function sends. Vercel's CDN consumes the shared-cache directives and
forwards only `Cache-Control: public` to the browser (observed in production with Vercel
Services), so a browser does not cache the list or the stats by itself and every page load asks the
CDN. The CDN does cache `GET`: `x-vercel-cache: HIT` with an `age` that grows up to `s-maxage`.
A `HEAD` request is not served from that cache (`MISS`, `age: 0`), so check caching with `GET`
(`curl -s -o /dev/null -D -`), not `curl -I`.

The lifetimes (BRA-28) follow from how often the data changes and from the Redis budget:

- **Freshness.** A review approved now is visible to every visitor within **`s-maxage` +
  `stale-while-revalidate` = 30 minutes** at most, usually within 15 plus the time to the next
  request. A moderator decides every review by hand, so it already waits much longer than that.
  The stats are at most 30 minutes old in the same way.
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
- **Cache keys** (BRA-31): two for the list (`?lang=ru`, `?lang=en`) and one for the stats. Every
  other spelling is `308`, `404` or `422`, all `no-store`. The URL variants, what the function
  answers for each and the known gaps (BRA-33) are in `engineering-guide.md` → "Cache keys".

Every API response also carries `X-Content-Type-Options: nosniff`, and the site-wide security
headers from `next.config.ts` apply to `/api/*` like any other path. The CSP is not loosened for
the API.

## Routing

On Vercel, `vercel.json` (Vercel Services) sends `/api` and `/api/*` straight to the FastAPI app in
`apps/backend/api/index.py` with the original path and query; Next.js never sees them. The rest of
this section describes the `next.config.ts` rewrites that still serve `/api/*` under `next start`
and would again if Next fronted the API.

There, all of `/api/*` reaches the app through two rewrites in `next.config.ts`
(`src/shared/config/routes.ts` → `API_REWRITES`):

| Request             | Rewritten to                     |
| ------------------- | -------------------------------- |
| `/api`              | `/api/index?__path=`             |
| `/api/:__api_path*` | `/api/index?__path=:__api_path*` |

`__path` and `__api_path` are **reserved**: only the rewrite adds them. The app's
`RestoreForwardedPath` middleware strips exactly the parameters the rewrite added and nothing
else (BRA-27):

- the **first** `__path` is the rewrite's own, wherever it stands (Vercel puts it first; local
  `next start` puts it where the client's query had a `__path`, or last);
- right after it, the rewrite's `__api_path` is either **one** `__api_path` whose decoded value
  equals the `__path` value exactly, or a run of one `__api_path` per segment of that `__path`, in
  order and with equal values; anything else right after it is not the rewrite's (local
  `next start` adds no `__api_path`). Vercel, observed on the production deploy
  (`x-nextjs-rewritten-query`, shown decoded): `GET /api/health` →
  `__path=health&__api_path=health`, `GET /api/nope/deep` → `__path=nope/deep&__api_path=nope/deep`.
  The single value may arrive raw or percent-encoded (`nope%2Fdeep`); both are compared decoded.
  The per-segment form is not observed and is still accepted; for a one-segment path the two forms
  are the same;
- when the function sees `/api/index` it routes the path in that `__path`; when it sees the
  original path, the parameters are stripped only if the `__path` names that same path.

Every other reserved parameter (a second `__path`, a client-sent `__api_path`, values that do not
match) stays in the query and meets the endpoint's strict query validation like any unknown
parameter: `422 validation_failed`, reason `unknown_field` (`invalid` when the name repeats), with
`no-store`. So `GET /api/stats?__path=x` or `?__api_path=x` cannot create a cacheable entry, and a
client-sent `__path` cannot change the route. `/api/health` validates no query, so there it is
`200` with `no-store`.

The rewrite source does not match another letter case: `/API/reviews` never reaches the function
and gets Next's HTML 404, not the error envelope (accepted in BRA-20; see `engineering-guide.md` →
"Cache keys"). A client sends the lowercase paths of this file.

Recorded local shapes (`next start`, pinned in `api-rewrites.test.ts`): Next **replaces** a
client-sent `__path` with its own and **keeps** a client-sent `__api_path`
(`/api/stats?__api_path=x` → `/api/index?__api_path=x&__path=stats`, repeats comma-joined). What
Vercel does with a client-sent reserved parameter is not recorded; the backend tests assume it is
appended after the rewrite's own, as for any other client parameter. If it were replaced, the
function could not see it, and the preview curls in the BRA-27 report are the check.

**Finding from the first deploy.** Vercel appends every named parameter of a rewrite's source to
the destination query, even when the destination already uses it. With the source written as
`/api/:path*`, `GET /api/reviews?lang=ru` reached the function as
`/api/index?__path=reviews&path=reviews&lang=ru` (visible in `x-nextjs-rewritten-query`), and the
app rejected `path` as an unknown parameter (`422`). Local `next start` and Next's config test
helpers do not append it, which is why the local suite missed it. The source parameter is
therefore named `__api_path`, a reserved name the middleware strips when the rewrite added it. Every other parameter name
keeps its normal meaning: `GET /api/reviews?lang=ru&path=x` is still `422 unknown_field` on
`path`. The backend tests replay Vercel's query shape, and a Vitest guard fails if a rewrite
introduces any parameter name other than the two reserved ones.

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

## Rules for changing the contract

- An endpoint, field, status, error code or reason changes in the FastAPI models, in
  `openapi.json` (`make openapi`), in the generated types (`pnpm api:generate`) **and** in this
  file, in the same commit.
- A pending review is never visible through any public endpoint.
- Breaking changes are announced in the Jira ticket before they ship, never silently.
