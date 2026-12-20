# Security headers and caching

Normative. Response headers come from `headers()` in `next.config.ts`, next to the rewrites.
There is no `vercel.json` and no `_headers` file. The values live in `src/shared/config`
(`security-headers.ts`, `cache-policy.ts`) and are tested through the real Next config.

## Security headers

Sent on `/:path*`: pages, files from `public/`, the atlas, `/_next/static` and the 404 page. The
one narrower rule that may set one of them is the CSP override for the
[Turnstile routes](#cloudflare-turnstile).

| Header                      | Value                                                                |
| --------------------------- | -------------------------------------------------------------------- |
| `Content-Security-Policy`   | see below                                                            |
| `X-Frame-Options`           | `SAMEORIGIN`                                                         |
| `X-Content-Type-Options`    | `nosniff`                                                            |
| `Referrer-Policy`           | `no-referrer`                                                        |
| `Permissions-Policy`        | `fullscreen=(self)`; every other listed feature is denied with `=()` |
| `Strict-Transport-Security` | `max-age=31536000`                                                   |

`X-Powered-By` is switched off (`poweredByHeader: false`).

## Content-Security-Policy

This is the policy of every path except the [Turnstile routes](#cloudflare-turnstile).

| Directive         | Sources                  | Why                                                       |
| ----------------- | ------------------------ | --------------------------------------------------------- |
| `default-src`     | `'none'`                 | Anything not listed below is blocked.                     |
| `script-src`      | `'self' 'unsafe-inline'` | Next bootstrap scripts and the atlas page's inline code.  |
| `style-src`       | `'self' 'unsafe-inline'` | Next stylesheets and the atlas page's inline styles.      |
| `img-src`         | `'self' data:`           | The atlas preview and inline images.                      |
| `font-src`        | `'self' data:`           | The atlas embeds its fonts; `next/font` self-hosts later. |
| `connect-src`     | `'self'`                 | The API is same-origin.                                   |
| `frame-src`       | `'self'`                 | The home page embeds the atlas in an iframe.              |
| `object-src`      | `'none'`                 | No plugins.                                               |
| `base-uri`        | `'none'`                 | Nothing uses `<base>`.                                    |
| `form-action`     | `'self'`                 | A form may only submit to this origin.                    |
| `frame-ancestors` | `'self'`                 | Only this site may frame its pages.                       |

No external origin is listed here. The only third party the policy admits is Cloudflare Turnstile,
and only on the routes below.

### Cloudflare Turnstile

The reviews form on the home page renders the Turnstile widget, the human check in front of every
write. Its script comes from `https://challenges.cloudflare.com` and the widget runs in an iframe
from the same origin, so the routes that host the form get that one origin in two directives. The
script is injected only when the form's widget comes within 200px of the screen (`onceVisible` in
`shared/lib`), so a visitor who never scrolls to the form never contacts Cloudflare:

| Directive    | Sources on the Turnstile routes                            |
| ------------ | ---------------------------------------------------------- |
| `script-src` | `'self' 'unsafe-inline' https://challenges.cloudflare.com` |
| `frame-src`  | `'self' https://challenges.cloudflare.com`                 |

Every other directive and every other header is the same as elsewhere. Cloudflare's
[CSP reference](https://developers.cloudflare.com/turnstile/reference/content-security-policy/)
asks for exactly these two when no nonce is used. `connect-src 'self'` is needed only for
pre-clearance mode, which the site does not use, and is already present. `style-src` and other
directives are not mentioned.

The origin is `TURNSTILE_ORIGIN` in `src/shared/config/turnstile.ts`, shared by the policy and the
script loader. The widget loads `api.js?render=explicit` on demand from the form and renders it in
React; if the script is blocked the form says so and keeps the send button disabled. The public
site key comes from `NEXT_PUBLIC_TURNSTILE_SITE_KEY`, inlined at build time so the page stays
static. Without it, `next dev` and tests use Cloudflare's always-pass test key; a production build
without a real key (or with a test key) shows "reviews are not accepted right now" instead of the
form.

The routes are listed in `TURNSTILE_ROUTES` (`security-headers.ts`): the home page (review form)
and the question page (`/psychologist`) in each language, `/`, `/en`, `/psychologist` and
`/en/psychologist`, built from `localePath`. The
old home URLs `/index` and `/index.html` are redirects to `/` and never serve the page, so they do
not need the policy.

**Adding a route that hosts the widget means adding it to `TURNSTILE_ROUTES`**, with the matching
test change, in the same change. List every URL that serves the page, rewrites and file name
included: headers match the requested path, not the rewrite destination. The policy belongs to the
loaded document, so a client-side navigation into a listed route keeps the policy of the page the
visitor came from; such a navigation to the widget needs a full page load.

How it is applied: the catch-all rule sets today's policy and one later rule per listed route
replaces only `Content-Security-Policy`. Next keeps the last value of a repeated header key, so the
order in `next.config.ts` matters.

Load the script from Cloudflare's URL; do not proxy or self-host it.

### `'unsafe-inline'` stays in `script-src`

Next.js emits small inline bootstrap scripts. A nonce-based policy needs middleware and
per-request rendering, which the Vercel Hobby limits rule out: every page is static. Hash-based
tightening is not done.

**Our own code adds no new inline scripts.** Anything that must run before first paint is a static
file. `'unsafe-inline'` is there for the framework and for the atlas page, and is not permission
to write more. The one inline `<script>` the site renders is the home page's JSON-LD (`type="application/ld+json"`): a data block the browser never executes, so CSP does not govern it. It is built from constants and escapes `<` so it cannot close its own tag; anything executable still goes in a static file.

### `'unsafe-eval'` exists only under `next dev`

React's development tooling needs it. It is added when Next reports the development server phase,
never in a build or a test. The gate is the phase, not `NODE_ENV`, which a shell can override.

### Adding an origin

Add it to the one directive that needs it, only on the routes that need it, with the reason
documented here and a matching test change.

## HSTS

One year, **without `includeSubDomains` and without `preload`**. The domain belongs to the team and
may host other subdomains; both directives affect them and cannot be undone quickly.

## Permissions-Policy

`fullscreen` is allowed for this origin for the atlas, which the home page will embed in an iframe.
The workbook export is a file download, which this header does not govern. A feature the site
starts to use moves from the denied list to the allowed one in the same change. Check the browser
console after editing the list: Chrome warns about names it does not recognise.

## Cache-Control

| Paths                                                               | Value                                                |
| ------------------------------------------------------------------- | ---------------------------------------------------- |
| Next.js pages (`/`, `/workbook`, `/kira`, `/licenses`)              | no rule; Next and the host set it                    |
| Atlas (both forms), `atlas-preview.jpg`, both `LICENSE-*.txt` files | `public, max-age=3600, stale-while-revalidate=86400` |
| `/_next/static`                                                     | set by Next: `public, max-age=31536000, immutable`   |
| `/api/*`                                                            | no rule; each function sets its own                  |
| 404                                                                 | no rule; Next sends `no-store`                       |

- **Pages** are Next.js output and get Next's and the host's own policy; no rule here overrides
  it. What Vercel sends for them is not verified until deployment is set up for the monorepo.
- **Unhashed files** are fresh for one hour, which covers a study session without downloading the
  1.6 MB atlas again. Chrome applies `stale-while-revalidate` to subresources such as the preview
  image, which may therefore be shown stale once, up to about 25 hours after a change. Page and
  iframe loads, the atlas included, revalidate as soon as the hour is over.
- **Never `immutable`** for a URL without a content hash: learners would keep a stale copy.

## Adding a file to `public/`

Every new file must be registered in `PUBLIC_FILE` (`public-files.ts`) **and** given a policy in
`PUBLIC_FILE_CACHE` (`cache-policy.ts`). An unregistered file fails the public-surface test; a
registered file without a policy fails the typecheck. Unhashed files, such as
`public/theme-init.js`, `public/locale-init.js` and the `team-avatar-*.json` animations, get the moderate policy and never `immutable`,
so a change to either reaches every visitor within the hour. Pages do not belong in
`public/`: a new page is a Next.js route.

## Known limits

- Next matches header sources without regard to case, so `/INDEX.HTML`, a 404, also carries the
  Turnstile policy. Its test helper matches case-sensitively and cannot show this.
- A percent-encoded spelling of the home page, such as `/index%2Ehtml`, keeps the policy without
  Turnstile.
- Under `next start`, Next's own `308` redirects (trailing slash, repeated slash) carry none of
  these headers. The page they lead to does. The same is expected of the permanent redirects from
  the retired page URLs (`LEGACY_REDIRECTS`).
- Cache rules match the exact file name. A percent-encoded spelling of a file is served with
  Next's default `public, max-age=0`.
- `/api/docs` loads Swagger UI from a third-party host, which this policy blocks. It is therefore
  not served on Vercel at all (BRA-6): only `make run` enables it locally, where these headers do
  not apply. The policy is not loosened for it.
- `/api/*` responses set their own `Cache-Control` (`no-store` by default) and
  `X-Content-Type-Options`; see [`api-contract.md`](../backend/api-contract.md).
