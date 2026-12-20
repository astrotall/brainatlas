# Neuroctivity

Static, bilingual neuroscience learning site for secondary-school students and learners preparing for GCSE/IGCSE, IB, AP Biology and related courses. The content is limited to the biology of the nervous system: anatomy, physiology and neurochemistry.

## Pages

The pages are Next.js routes in `apps/web`; the atlas and the licence texts are files in `apps/web/public/`, served from the site root exactly as they are.

- `/` — course topics, the atlas entry point, and the curated external resource library.
- `/workbook` — bilingual searchable topic guide, topic-specific quizzes with explanations, and private local notes with text export.
- `/kira` — short, self-contained neuroscience quiz. Answers are not saved.
- `/library` — every external source (atlases, articles, videos, scientific libraries) with search and a category filter; the home page shows three picks per category.
- `/licenses` — the licences of the atlas data, each with its own page and full text (`/licenses/freesurfer`, `/licenses/atlas-data`).
- `/privacy` — what the site stores, where and for how long.
- `/psychologist` — a form to ask a question before the free session with a psychologist; the question goes to the team's Telegram group, and the page shows how many were asked.
- `/atlas` (the file `mozg-3d-atlas-2.html`; its old addresses redirect here) — the interactive 3D brain atlas: 28 structures, 13 animated processes (memory, stress physiology, reward prediction error, sleep, vision, speech, movement, pain, attention, circadian rhythm, plasticity, hunger, breathing), 9 neurotransmitters, a "find the structure" trainer, search, and reference cards (what is real on the model, limits of the model, licences). Opens with `?mode=<id>` to start on a given topic, for example `?mode=p:memory` or `?mode=c:dopamine`.
- `LICENSE-freesurfer.txt` — required licence for the modified surface data.
- `LICENSE-atlas-data.txt` — notices for the other atlas data (MNI152 template, CBIG, three.js).

There is no account system. The API in `apps/backend/` accepts visitor reviews, holds them until a moderator approves them (supplying the translation) or rejects them in Telegram, and lists approved ones; it forwards a question for the psychologist to the team's Telegram group without storing it; it also counts unique visits per UTC day without cookies or stored IP addresses (see [`.claude/backend/api-contract.md`](.claude/backend/api-contract.md)). The home page shows the approved reviews and sends new ones through it, behind Cloudflare Turnstile; every page reports one visit per load and shows today's and the total count in the footer. Workbook notes and best quiz scores are stored in the browser's local storage on the learner's device; notes can be exported as a text file. Nothing is sent to a server. The atlas has Three.js, its data and the fonts embedded in the page, so it works offline; the fonts are embedded too (Manrope, SIL OFL 1.1; monospaced labels use the system font), so the site makes no third-party requests apart from Cloudflare Turnstile, which the home page loads for the review form once the visitor scrolls to it.

The brain atlas always uses a dark interface and 3D viewport for consistent contrast. The light/dark theme preference changes the homepage, workbook, and quiz, but does not affect the atlas. Every page has an English version under `/en` (`/en`, `/en/workbook`, …); the flags switch between the two addresses. A visitor who chose English, or who comes from outside the CIS (judged in the browser from its languages and time zone; nothing is sent anywhere), is taken to the English page. The choice is shared with the atlas.

## Brain model

- **Cortex** — the fsaverage5 pial surface from FreeSurfer: 10,242 vertices per hemisphere, an average of MRI scans of 40 people (a population template, not an individual scan). Cortical zones are highlighted along the gyri of the Desikan–Killiany atlas, transferred to fsaverage5 by spherical registration; hovering over the cortex names the gyrus.
- **Deep structures** — thalamus, striatum, hippocampus, amygdala, nucleus accumbens, brainstem, cerebellum and corpus callosum are surfaces built from the FreeSurfer segmentation of the MNI152 template (ICBM 152 nonlinear, 6th generation; CBIG repository). The corpus callosum follows its real midline profile (genu, rostrum, body, splenium). Small brainstem and hypothalamic nuclei cannot be resolved by MRI at this scale and are drawn schematically at their MNI coordinates; pathways are schematic too.
- Highlight colours identify the role of a region in the chosen topic (activity increased / decreased, structural change, pathway), not measured brain activity.

Attribution: "This product includes FreeSurfer developed by CorTechs Labs, Inc. and The General Hospital Corporation. FreeSurfer © The General Hospital Corporation (Boston, MA)." The full FreeSurfer Software License Agreement is included in `LICENSE-freesurfer.txt`, as required. The atlas itself also shows all notices under "About the model → Licences".

## Embedding the atlas

The atlas supports an embed mode, `?embed=1&mode=p:memory`: it hides its interface, keeps the camera still and lets the visitor rotate the model. The home page's first screen embeds it this way (`ATLAS_EMBED_URL`). In embed mode the atlas page and its WebGL canvas are transparent and its loading screen is hidden, so the model sits directly on the site's background with no dark backdrop. The frame element is `color-scheme: normal` (`scheme-normal`), matching the atlas document: when the two differ, as on the dark theme, browsers paint an opaque white backdrop behind a transparent frame; bump the `v` parameter of `ATLAS_EMBED_URL` whenever the atlas file changes, because the file is cached for an hour. The frame is `loading="lazy"`, so a phone that shows it below the first screen downloads the 1.6 MB atlas only when the visitor scrolls near it; the 10-second timeout starts when the frame comes into view. If the frame is blocked, loads something other than the atlas, or the atlas does not appear within those 10 seconds, the frame is replaced by `atlas-preview.jpg`, a rendered still of the model; the link to the full atlas always works. Switching the interface language reloads the frame, because the atlas reads `conn_lang` once when it starts. Security headers and cache rules are set in `next.config.ts`; the Content-Security-Policy allows only same-origin framing, except that the home page also allows Cloudflare Turnstile's script and iframe (`https://challenges.cloudflare.com` in `script-src` and `frame-src`) (see [`.claude/docs/security-headers.md`](.claude/docs/security-headers.md)).

## Development

The site is a [Next.js](https://nextjs.org/) App Router app (TypeScript, Tailwind CSS), statically generated and hosted on Vercel; the API is FastAPI in Python Vercel Functions under `/api`. Requires Node.js 22.18+ with pnpm (the version is pinned in `package.json`), and Python 3.12 with [uv](https://docs.astral.sh/uv/) for the API.

It is a pnpm workspace run with [Turborepo](https://turborepo.com/): the site is `apps/web`, the API is `apps/backend`. From the repo root:

```sh
pnpm install            # every package, and the git hooks
pnpm dev                # site on http://localhost:3000 and API on http://127.0.0.1:8000
pnpm dev:web            # the site alone
pnpm build              # every route must be listed as static
pnpm storybook          # component catalogue on http://localhost:6006
pnpm run ci             # typecheck + lint + FSD structure + API types check + tests + format check
pnpm backend:gate           # the Python gate (make check test coverage-gate in apps/backend)
pnpm backend:openapi        # regenerate the committed OpenAPI schema after an API change
pnpm api:generate       # regenerate the frontend API types from it
```

Run `make install` once in `apps/backend` to create the Python environment from `uv.lock`; the other `make` targets (`run`, `check`, `test`, `fix`) work there too. The site's dev server forwards `/api/*` to the API's, so `pnpm dev` starts both.

Project rules, architecture and the contribution workflow are in [CLAUDE.md](CLAUDE.md), [CONTRIBUTING.md](CONTRIBUTING.md) and [`.claude/`](.claude).

## What is public

The Next.js pages (`/`, `/workbook`, `/kira`, `/library`, `/licenses`, `/privacy`, `/psychologist`), each also under `/en`, and exactly the files in `apps/web/public/`, at the site root: the atlas, its preview image, the two licence texts, `theme-init.js`, which applies the saved theme before the first paint, `locale-init.js`, which picks the language before the first paint, and the three animated team avatars (`team-avatar-*.json`, Lottie). `/mozg-3d-atlas-2` is a rewrite to the atlas file. The old page URLs `/index`, `/index.html`, `/workbook.html` and `/kira.html` permanently redirect to the new pages, keeping their query strings. Everything else in the repository returns 404.

## Deploy

One Vercel project serves both apps on one origin through [Vercel Services](https://vercel.com/kb/guide/vercel-services) (Beta). The root `vercel.json` declares `web` (`apps/web`, Next.js) and `backend` (`apps/backend`, FastAPI, `api.index:app`) and sends `/api` and `/api/*` to the backend. In the project settings the Framework Preset must be **Services** and the Root Directory the repository root. Backend secrets are listed in `.claude/backend/engineering-guide.md`. The interactive API docs are never served on Vercel; `/api/openapi.json` is. Canonical URLs, Open Graph, `robots.txt` and `sitemap.xml` use the production host Vercel provides; set `SITE_URL` (for example `https://neuroctivity.ru`) once the site has its own domain. The site build needs the public Turnstile site key in `NEXT_PUBLIC_TURNSTILE_SITE_KEY`; without it the home page shows the reviews but does not accept new ones.

The atlas describes the healthy brain only (anatomy, physiology, neurochemistry) and is not a diagnostic tool. The workbook provides independent practice on concepts relevant to ЕГЭ, GCSE/IGCSE, IB, and AP; it is not an official exam question bank. The external research links are third-party resources. Their content, access requirements, and age suitability are set by their respective publishers; advanced papers should be used with teacher guidance.
