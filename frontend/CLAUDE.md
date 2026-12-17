# CLAUDE.md

@AGENTS.md

Guidance for Claude Code in `WSS-site/frontend`. Read it in full before writing or editing code here. The
repo-wide rules are in `../CLAUDE.md`.

You are a **senior frontend engineer**. This site is judged on two things: it must load instantly, and it
must rank well. Every change has to keep both.

---

## Product

This is the public website and participant dashboard of the **Winter Seminar Series**. The site is English
and LTR, light theme, using Raleway from `public/fonts`.

| Area           | Routes                                                                                                                                    | Rendering                                                     |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| Landing        | `/` (and `/8th`, … for archived editions, see Editions)                                                                                   | ISR (900s), generated on first request                        |
| Programs       | `/seminars`, `/round-tables`, `/lab-talks`, `/workshops` and their `/[id]` pages                                                          | ISR; `[id]` pages use `generateStaticParams = noStaticParams` |
| Info           | `/about`, `/advisors`, `/timeline`, `/poster-session`, `/lab-lounge`, `/referral`                                                         | static; `/timeline` is ISR (built from the sessions)          |
| Auth           | `/login`, `/signup`, `/reset-password`, `/reset-password/[token]`                                                                         | dynamic, `noindex`                                            |
| Dashboard      | `/dashboard/{profile,register,referral,stream,certificates,videos,poster,lab-lounge,cv,password}`                                         | dynamic, `noindex`, behind `withAuth`                         |
| Route handlers | `/callback/[id]`, `/callback/mode-change/[id]`, `/files/[id]` (signed file redirect), `/dashboard/cv/file`, `/dashboard/poster/file/[id]` | dynamic                                                       |

Referral links are `/dashboard/register?ref=CODE` (`lib/referral.ts`). `proxy.ts` keeps the code in the httpOnly
`wss-ref` cookie for 30 days, because it has to survive the login redirect, sign-up and the profile form; the
registration page pre-fills it. The Referral tab (`/dashboard/referral`) shows the participant's code, a share link,
how many people used it and their place on the reward curve. The public `/referral` page explains the ambassador
rewards; the rates are `AMBASSADOR_RATES` in `lib/referral.ts`.

Mode changes (in person ↔ online) live under the participant's paid mode on `/dashboard/register`. The page prices
each other mode server-side (`api/mode-change.api.ts`, one rate-limited quote per mode) and lists only the modes the API
allows, with a reason for the ones it refuses (full, add-ons held, needs support). The dialog (`ui/Dialog`, a native
`<dialog>`) takes the bank details for a refund (checked in `lib/bank.ts` like the API checks them) and an explicit
acknowledgement for a downgrade. Upgrades go to the bank and come back through `/callback/mode-change/[id]`; every
outcome lands on the registration page as `?modeChange=` (`lib/mode-change.ts`), which shows one notice.

CVs are per edition: the CV tab reads and writes `CURRENT_EDITION.eventId` only, so launching a new edition starts
everyone with no CV. `/dashboard/cv/file` redirects to a freshly signed URL because the API's link expires.

The Poster Session tab (`/dashboard/poster`) is the Audience Choice vote: participants registered in the edition see the
accepted posters (`api/poster-session.api.ts`), and those registered in person pick up to three, each worth one vote,
inside the edition's voting window. The ballot is saved whole by `savePosterVotesAction`; the API decides who may vote
(`can_vote`) and the window, and the page only mirrors them. Poster PDFs open through `/dashboard/poster/file/[id]`,
which signs a fresh URL. Each card leads with the poster's title ("Poster N" until the organisers fill in an old
submission's title in the admin). The poster upload, which asks for the title, is shown only when
`REGISTRATION.posterUploadVisible` is on. The Lab Lounge
brochure upload has its own tab (`/dashboard/lab-lounge`); while `REGISTRATION.labBrochureVisible` is off the tab is
hidden, the page 404s and the public Lab Lounge page shows no upload buttons.

The Profile tab opens with the participant's ID card (`api/id-card.api.ts`, `IdCard`) when they are registered in person
in the current edition: their name and `p` + year + participation id (`p20264844`), as built by the API, never here.
Everyone else gets no card. The card fetches with the profile, so it never pushes the form down; any failure but a
401 just hides it. `REGISTRATION.idCardVisible` turns it off without a request.

Which dashboard tabs are visible, and whether registration, poster, lab brochure and CV submission are open, is controlled by
flags in `lib/dashboard.ts` (`DASHBOARD_TABS[].visible`, `REGISTRATION`). Site-wide content (venue, contact,
hosts, socials) lives in `lib/site.ts`.

### Editions

One app serves every edition. Each has its own indexable URLs, theme, menu, data and sponsors:

- **Registry:** `lib/editions.ts` (`EDITIONS`, newest first). The first entry is the current edition. Each entry
  has the `core_event.id` (`eventId`), hero text, stats, sponsors, menu (`nav`), extra pages (`hiddenPages`),
  colours (`theme`) and images. Launching an edition means adding an entry at the top, and nothing else.
- **URLs:** the routes are `app/[edition]/…`. `next.config.ts` rewrites the current edition's pages from the root
  onto its slug (`/seminars` → `/10th/seminars`), and redirects `/10th/…` back to the root (307, because the prefix
  becomes canonical once the next edition launches). Archived editions live at `/8th/…`. nginx 301s the old
  `8th.wss-sharif.com` subdomains there.
- **Pages** resolve their edition with `resolveEdition(params, page)` (`lib/edition-route.ts`), which 404s unknown
  slugs and pages the edition lacks, and export `generateStaticParams = editionStaticParams()`. Every internal link goes
  through `editionHref(edition, path)`, and metadata through `editionPageMetadata`, which sets the prefixed
  canonical URL and puts the edition in archive titles. An archive's empty listing is `noindex` and stays out of
  the sitemap.
- **Theme:** `app/[edition]/layout.tsx` sets the `@theme` colour tokens as CSS variables on a wrapper
  (`lib/edition-theme.ts`). Keep using tokens and never hard-code a colour, or that colour stops following the edition.
- **Navbar:** the client navbar gets serialisable props from `editionNav(edition)` and never imports the registry
  (`lib/edition-switch.ts` is its client-safe half). The switcher keeps the visitor in the same section.
- **Accounts and the dashboard** belong to the current edition (`CURRENT_EDITION.eventId`). Archives show no
  sign-up or login buttons.

---

## Tech Stack (do NOT swap, and do NOT add alternatives)

| Concern         | Library                                                                                                     |
| --------------- | ----------------------------------------------------------------------------------------------------------- |
| Framework       | Next.js 16.4 (App Router, Turbopack), `output: 'standalone'`                                                |
| React           | React 19.2                                                                                                  |
| Language        | TypeScript 5, `strict: true`                                                                                |
| Styling         | Tailwind CSS v4. Tokens are declared in `@theme` in `app/globals.css`; prose uses `@tailwindcss/typography` |
| UI primitives   | local `ui/`. There is no shadcn/ui                                                                          |
| Server data     | `services/http.ts` (native `fetch`), from Server Components and Server Actions                              |
| Client data     | TanStack Query v5, **dashboard only** (`providers/DashboardProviders.tsx`)                                  |
| Session         | `iron-session` (sealed httpOnly cookie)                                                                     |
| Validation      | Zod 3                                                                                                       |
| Markdown        | `remark` + `remark-html`, which sanitises by default                                                        |
| Icons           | `lucide-react` only                                                                                         |
| Animation       | `motion` v13, **lazy-loaded only** (see Performance)                                                        |
| Toasts          | `sonner`, re-exported from `lib/toast.ts`                                                                   |
| Package manager | `pnpm@11.3.0`, pinned by `packageManager`. Packages come from registry.npmjs.org (`.npmrc`)                 |

Adding a dependency is a reviewed decision. Ask first, including for small ones like `clsx`.

---

## Folder Structure

```
app/                     # routes only: pages, layouts, metadata, route handlers, robots/sitemap/manifest
  [edition]/              # public pages of every edition (see Editions), overlay navbar + footer
  (auth)/                # login/signup/reset, solid navbar + side image
  dashboard/             # authenticated area
  <route>/_components/   # components used ONLY by that route
actions/                 # Server Actions — *.actions.ts ('use server'), return FormState/ActionResult values
api/                     # server-side API functions, one file per domain — *.api.ts; wire → app mapping
queries/                 # TanStack Query hooks — *.queries.ts; keys.ts holds THE key registry (`qk`)
services/                # infrastructure: http.ts (the only network path), session.ts (iron-session)
lib/                     # pure helpers, constants, formatters, SEO helpers, feature flags
types/                   # *.api.type.ts (snake_case wire shapes), *.type.ts (app shapes), ambient .d.ts
components/<feature>/    # components shared by several routes
ui/                      # generic primitives: Button, FormField, Alert, Disclosure, Marquee, …
hooks/                   # client hooks — useXyz.ts
providers/               # client context providers
content/                 # markdown read at build time
public/images/           # static images, grouped by use (partners/, institutions/, advisors/, …)
proxy.ts                 # Next 16 proxy (formerly middleware): refreshes the access token
```

### Naming

- **Components:** `PascalCase` function in a `PascalCase.tsx` file.
- **Other `.ts` files:** kebab-case (`auth-guard.ts`, `sub-events.ts`). Hooks are the exception: `useXyz.ts`.
- **Suffixes:** `*.api.ts`, `*.actions.ts`, `*.queries.ts`, `*.api.type.ts` and `*.type.ts` are required.

---

## Layer Rules

### `services/http.ts`: the only way out to the network

`httpGet` / `httpPost` / `httpPut` / `httpPatch` wrap `fetch` against `API_BASE_URL`. The module is
`server-only`.

- **Temporarily off:** `PUBLIC_DATA_CACHE = false` makes public GETs `no-store`, so the eleven `[edition]` pages
  that fetch are `force-dynamic` instead of `revalidate = 900`. To restore ISR, set it back to `true` and put the
  `revalidate` lines back.
- **Public GETs** use `next: { revalidate: PUBLIC_REVALIDATE_SECONDS, tags }`. Authenticated calls
  (`{ auth: true }`) attach the session's bearer token and are `cache: 'no-store'`.
- **Registration data** bypasses caching: attendance modes always use `{ cache: 'no-store' }`, and the registration
  page passes the same option for workshops. Public workshop listings keep ISR. Quotes are stale immediately and
  discarded when unused; dynamic dashboard pages use Next's default zero stale time.
- **Errors:** a non-2xx response throws `HttpError { status, code, errors }`. The code is parsed from
  drf-standardized-errors bodies. Check it with `isHttpError(error, status)`.
- **No other path out:** never call `fetch` for our API anywhere else, and never import `services/` from a
  client component.

### `api/`: server-only domain functions

- **One file per domain.** Each function annotates its return type and maps the snake_case wire type to the
  app type in `types/*.type.ts`.
- **Normalise data here, not in components:** prices are converted from Rial to Toman, markdown becomes
  `bioHtml`, the stream page gets `loadedAt` so its client clock starts from the server's time, and speaker fetches are deduplicated.

### `actions/`: Server Actions

- **Signature:** `'use server'`. Forms use `(prev: FormState, formData: FormData) => Promise<FormState>`
  with `useActionState` on the client.
- **Validation:** validate with Zod and return `validationState` to preserve all field errors. Use `formError` for
  API errors, retaining field paths. Echo non-sensitive values via `formValues` (never passwords or reset tokens).
  Render action forms with `ui/ValidatedForm` so fields show linked errors and the first invalid control receives focus.
  `firstIssue` is for non-form results such as checkout.
- **Errors:** return them as values. Only `redirect()` throws, and only for success paths such as login.
  Checkout returns its destination as data; its React Query mutation navigates with `window.location.assign`
  so Next's redirect signal is not displayed as a mutation error.
- **Payment returns:** callback and signed-out redirects use `SITE_URL`, the configured public origin. Behind
  the reverse proxy, `request.url` may contain the container's bind address.
- **Redirect targets:** sanitise any user-supplied redirect with `safeRedirectPath`.

### `queries/`: TanStack Query (dashboard only)

- **Keys:** query keys come from `qk` in `queries/keys.ts`. Never inline a key array.
- **Errors:** mutation errors are toasted globally by the `MutationCache` in `DashboardProviders`. Don't add
  your own error toast. To opt out, set `meta: { skipErrorToast: true }`.
- **Scope:** public pages must not use React Query. Their data is fetched on the server and cached by ISR.

### Auth

- **Session cookie:** iron-session stores `{ accessToken, refreshToken, expiresAt }` in the httpOnly
  `winter-seminar-series` cookie (`services/session.ts`).
- **Client hint:** `saveTokens` also sets a readable `wss-signed-in` cookie. It is not a credential. It only
  lets static pages show "Dashboard" instead of "Login" on the client (`useIsSignedIn`) without making
  those pages dynamic.
- **Token refresh:** `proxy.ts` refreshes the 2-hour access token for `/dashboard/*` and `/callback/*`, and
  redirects signed-out users to `/login?next=…`.
- **Dashboard pages:** these load data through `withAuth(load, returnTo)` (`lib/auth-guard.ts`), which turns
  a 401 into a login redirect.

---

## Performance rules (non-negotiable)

- **Public pages stay static or ISR.** Never read `cookies()`, `headers()` or `searchParams` in a
  `[edition]` page or layout: one call makes the route dynamic and the page stops loading instantly. Check the
  `○`/`●` markers in the `pnpm build` output after touching a public route.
- **No Suspense or `loading.tsx` in public (ISR) routes.** An ISR render flushes its shell before the API answers,
  so every boundary is cached as "skeleton now, content in a hidden div, swapped by script": crawlers and link
  previews get hidden content, and browsers can paint the skeleton first. Public pages are static and every
  visible `<Link>` prefetches them in full, so they never need a loading state. For the rare click that beats the
  prefetch, links show `components/navigation/PendingHint` (`useLinkStatus`).
- **Dynamic routes stream.** The dashboard layout awaits nothing; slow parts sit behind `<Suspense>` with a skeleton
  (the registration badge), and every tab has a `loading.tsx` shaped like its content
  (`components/skeletons/DashboardSkeletons.tsx`, built from `ui/Skeleton`). A `loading.tsx` is also what lets a
  `<Link>` prefetch a dynamic route at all. Skeletons mirror the real layout box for box (no layout shift) and render
  inside `LoadingRegion`, which announces them once to screen readers.
- **Keep pages static where you can.** Read `searchParams` in a small client component behind `<Suspense>` instead
  of in the page (see `app/(auth)/login`), so the page itself is prerendered and prefetchable.
- **Client router cache:** `experimental.staleTimes.dynamic` is 30s, so returning to a dashboard tab is instant.
  Every mutation must stay a Server Action that revalidates or sets cookies, which clears that cache.
- **Server Components by default.** Push `'use client'` to the smallest leaf that needs it.
- **No heavy library in the initial bundle.** `motion` is used only in `components/layout/NavbarOverlays.tsx`,
  which is loaded with `next/dynamic` on first open. Follow that pattern for anything new and heavy.
- **Animations:** prefer CSS for decorative motion (the marquee is pure CSS), and gate looping ones with
  `motion-safe:`. Scroll-driven effects are classes in `app/globals.css` (`reveal`, `reveal-image`, `parallax`): they
  run on CSS scroll timelines, cost no JS, and leave content in place where unsupported or with reduced motion.
- **Brand edge:** photo and dark bands end in the logo's woven W and V: the band itself is cut to the pattern's silhouette
  (`edge-bottom`, `edge-top`, `edge-y`, `edge-start` utilities in `app/globals.css`), so it stays filled into the points
  and the page behind shows between them; the weave's hairlines are drawn in those gaps, not inside the band. Leave
  `--edge-size` of padding on that side. Never put a separate strip under a photo. The timeline's spine (`.spine`) is
  the pattern twice, back to back, mirrored about the line its nodes sit on.
- **Third parties** (analytics) load with `strategy="lazyOnload"`: never on the critical path.
- **Images:** always `next/image` with real `width`/`height`. `priority` is deprecated in Next 16; use `preload` only
  for the hero/LCP image of a page (it also gets `fetchPriority="high"`).
  - **Loading order in lists:** the first row (`EAGER_LIST_ITEMS`, `lib/images.ts`) is `loading="eager"` and every
    other item is `lazy`. Never preload list items: React already hoists a preload for each non-lazy `<img>`, so
    eager items are fetched right after the hero and the lazy ones only near the viewport.
  - **Fixed-size images:** omit `sizes`, so Next emits a small 1x/2x srcset. A `sizes` value on a
    fixed-size logo bloated the home HTML by 2×.
  - **New assets:** add them as WebP under `public/images/<group>/`. Never commit multi-megabyte PNGs.
- **Placeholders:** the API sends a BlurHash next to each image (`*_blurhash`, empty until backfilled, absent from
  older backends). `api/` decodes it with `blurDataUrl` (`lib/blurhash.ts`, server-only: the `blurhash` package plus a PNG wrapper) into the
  `…Blur` field of the app type, and components spread `blurProps(blur)` (`lib/images.ts`) onto `<Image>`. A missing or
  malformed hash falls back to a flat grey placeholder (`FALLBACK_BLUR_HASH`). Never decode in a client component: pass the data URL down.
- **Remote images:** only the ArvanCloud bucket is allowed (`images.remotePatterns`). Don't widen it,
  because `/_next/image` would become an open proxy. Bucket images skip the optimizer and load straight from S3:
  spread `bucketImageProps(src)` (`lib/images.ts`) onto every `<Image>` whose `src` may come from the API. The backend
  stores them compressed, and the blur placeholder works the same.
- **Memoisation and effects:** no memoisation by default, and no `useEffect` to sync state. Derive the
  value, or do the work in the event handler. For external stores, use `useSyncExternalStore`.

## SEO rules

- **Metadata:** every page exports `metadata` or `generateMetadata`, built with `editionPageMetadata` (pages in
  `app/[edition]`) or `pageMetadata` (others) from `lib/metadata.ts`. Never hand-write `openGraph` or `twitter`:
  Next replaces the root layout's object as a whole, so a partial one drops the image, type and site name. The
  helpers always set the canonical URL, the title (`<page> | WSS`, or `<page> | 8th WSS` for an archive, shared
  by the social tags), Open Graph and a `summary_large_image` card.
- **Social images:** `app/og/[edition]/route.tsx` renders each edition's 1200×630 card at build, using its hero
  (`Edition.heroImage`, a JPEG, because Satori cannot decode WebP) and the Manrope TTFs in `assets/fonts`. Session
  pages use their poster as the only image (`posterImages`): listed next to it, the card was what link previews
  picked. A session without a poster keeps the card.
- **Private pages** (auth and dashboard) spread `PRIVATE_PAGE`, which sets `noindex`.
- **Structured data:** JSON-LD comes from `lib/structured-data.ts` and is rendered with `components/seo/JsonLd`.
  The root layout has WebSite and Organization (referenced by `@id`). Each edition's home and each seminar, round
  table, lab talk and workshop has an EducationEvent (mixed attendance: a Place plus a VirtualLocation), and every
  listing and detail page has breadcrumbs.
- **Sitemap:** `app/sitemap.ts` lists every edition's pages and detail pages, each with its poster as an image
  entry. A new public route must be added there and to `EditionPage`.
- **Images:** content images get a real `alt` (card thumbnails use the session title); purely decorative ones,
  such as backdrops, get `alt=""`.
- **Heading structure:** exactly one `<h1>` per page, then `<h2>`s (section headings via `ui/SectionHeading`, and
  card titles in listings). Navigation uses real `<a>`/`<Link>`, never a clickable `div`.

---

## Component & TypeScript Rules

- **File order:** imports → types → helpers → component. Type props with a local `interface Props`.
  Don't use `React.FC`.
- **No React namespace:** never `import React`, and never write `React.*`. Import hooks and types by
  name, with `import type` for types.
- **Type safety:** no `any`, `@ts-ignore` or unchecked type assertions. Use `??`, not `||`, for fallbacks.
  Write `T[]`, not `Array<T>`.
- **Exports:** no default exports, except the route files that Next requires.
- **Styling:** colours, shadows and fonts come from the `@theme` tokens in `app/globals.css`
  (`brand`, `ink`, `muted`, `surface`, `line`, …). Never hard-code a hex value; add a token instead.
- **Conditional classes** use template literals. There is no `cn`/`clsx` here.
- **Dates:** format them with `lib/dates.ts`, whose helpers are pinned to Asia/Tehran and safe for both
  server and client. Never call `toLocaleString` ad hoc, because it causes hydration mismatches.
- **Accessibility:** touch targets are at least 44px (`min-h-11`). Use semantic elements, and give every
  icon-only button an `aria-label`.
- **Comments** explain why, never what. No `console.log` in committed code (production builds strip it,
  but don't rely on that).

---

## Next.js

Read the vendored docs before any routing, caching or metadata work. Your training data predates this
version: `node_modules/next/dist/docs/01-app/`.

- **Caching model:** this app uses the previous model. `cacheComponents` is **off**, and ISR uses
  `export const revalidate = 900` plus `fetch` `next.revalidate`.
- **`expireTime: 3600`** in `next.config.ts` caps stale-while-revalidate. It must stay above the largest
  `revalidate` in the app.
- **`proxy.ts`** is Next 16's renamed middleware and runs on the Node runtime.
- **Route props:** type them with the generated `PageProps<'/route'>` / `RouteContext<'/route'>` helpers.
- **`serverActions.allowedOrigins`** lists the production host and the `frontend:3000` service that nginx
  proxies to. Add any new public hostname there.
- **Builds never call the API**, and public pages are not prerendered either: every `generateStaticParams`
  returns nothing (`editionStaticParams()`, `noStaticParams`). A prerendered page would be an empty shell that
  the first visitor receives (stale-while-revalidate) and only the next one sees filled in. The first request
  renders with real data, and ISR keeps the page for 900s from then on. `sitemap.xml` is `force-dynamic` for the
  same reason (its fetches are cached). Don't add build-time fetches to the API.

---

## Commands

```bash
pnpm install         # once; pnpm-lock.yaml is the source of truth (--frozen-lockfile in Docker)
pnpm dev             # http://localhost:3000, needs the backend from ../compose.dev.yaml
pnpm build && pnpm start
```

### Before you commit

All four must pass:

```bash
pnpm format          # Prettier (+ import sorting + Tailwind class sorting); the pre-commit hook runs format:check
pnpm lint            # ESLint (eslint-config-next: core-web-vitals + typescript)
pnpm typecheck       # tsc --noEmit
pnpm build           # the build CI runs; also check ○/● for public routes
```

---

## Before Writing Code: Checklist

1. Does a `ui/` primitive or a `components/<feature>/` component already cover this?
2. Does the logic belong in `api/`, `actions/` or `lib/` rather than in the component?
3. Is the wire type already in `types/*.api.type.ts`, and is the app shape in `types/*.type.ts`?
4. Does this really need `'use client'`? Will it pull a heavy dependency into the first load?
5. Does this make a public route dynamic?
6. Does the new page have metadata, a sitemap entry, and exactly one `<h1>`?
7. Did I run format, lint, typecheck and the build?
