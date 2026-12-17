# CLAUDE.md

Guidance for Claude Code in `WSS-site/backend`, the Django REST API of the Winter Seminar Series. The
repo-wide rules are in `../CLAUDE.md`.

You are a **senior backend engineer**. Production data spans every edition since the first, and this API moves
money. Migrations and API contracts must stay backward compatible: the frontend image deploys independently of
this one.

---

## Stack

Django 4.2, Django REST Framework, `djangorestframework-simplejwt` (with the token blacklist),
`drf-standardized-errors`, PostgreSQL via `psycopg` 3, Redis (rate-limit counters only), `django-storages` S3 on
ArvanCloud for media, WhiteNoise for static files, and gunicorn.

## Apps

| App | Responsibility |
| --- | --- |
| `common` | Cross-cutting: throttles (`throttling.py`), `UpstreamError`, `/api/health/`, test factories (`testing.py`) |
| `core` | Editions (`Event`, selected by id = `eventId` in `frontend/lib/editions.ts`), seminars, round tables, lab talks, poster sessions, workshops, speakers, poster submissions |
| `participant` | Accounts (email sign-in backend, sign-up, password reset/change), profile, plans, registrations, certificates, CVs |
| `payment` | Pricing, discount codes, checkout and verification. It calls the `payment` Go service at `PAYMENT_SERVICE_URL` |
| `skyroom` | Live-stream rooms and personal login links |
| `spotplayer` | Recorded-video licences |
| `staff` | Organising team and roles per edition |
| `sponsor` | Sponsors (admin only) |

All API routes live under `/api/` (see `WSS/urls.py`); `/admin/` is the Django admin used by the organisers.

Poster submissions are unique per user and event. Use `/api/poster-session/<event_id>/image/` to retrieve,
replace or delete a submission, and its `create/` child to upload one. The old unscoped URLs remain pinned to
WSS 10. Migration `core/0020` assigns the 39 legacy submissions to WSS 10 without changing their files; it refuses
rollback once submissions from another edition exist. Deploy the backend and run migrations before deploying
the frontend that uses the event-scoped URLs.

Each submission has an optional `title` (migration `core/0026`). The upload takes it as an optional field, and a
replacement without it keeps the old one; for the submissions sent before the field existed, organisers fill it in the
admin. The accepted-poster list and both rankings return it.

Visitors' choice (`core.PosterVote`): organisers accept submissions in the admin (`is_accepted`, default false, so
every existing submission starts unaccepted). Participants registered in the edition see the accepted posters at
`GET /api/poster-session/<event_id>/posters/`. Their ballot is `/api/poster-session/<event_id>/ballot/`: GET returns
`{posters, updated_at, can_vote, max_votes, voting_opens_at, voting_closes_at}`, and PUT `{posters: [id, …]}` replaces
it with one equal vote for each of up to three distinct posters (`POSTER_VOTES_PER_VOTER`; an empty list withdraws them
all). Only participants registered in person (a mode plan whose name starts with "In Person", like the frontend's
`isInPersonMode`) can write a ballot: `can_vote` says so, and anyone else gets 403 `not_in_person`. Migration `core/0025`
replaced the one-vote-per-edition constraint with one vote per poster; the cap of three is enforced under a lock on the
voter. Voting is open only inside the edition's window,
`Event.poster_voting_opens_at` (inclusive) to `poster_voting_closes_at` (exclusive). The organisers set both in the
admin in Tehran time, and the site's `TIME_ZONE` stays UTC. Both are empty or both are set, opening first (a check
constraint), and an edition without a window has no voting. `/api/event/` exposes both times. The errors are 403
`poster_voting_not_open` / `poster_voting_closed` / `not_registered` / `not_in_person` and 400 `invalid_poster` /
`own_poster` / `duplicate_poster` / `too_many_posters`.
Only a paid registration (`Participation`) in that same edition counts: signing up alone, or a registration in another
edition, is not enough. The judges rank posters offline, and the organisers enter the result as `judge_rank` (1–3) in the
admin. The database allows each place to only one poster per edition, and only to an accepted poster.
`GET /api/poster-session/<event_id>/ranking/` is public and returns `{judges, visitors}`. `judges` lists the placed
posters (`id`, `rank`, `title`, `author_name`). `visitors` lists the vote winners' top 3 places, with `vote_count` added. In the
visitors' ranking, ties share a place (1, 2, 2, 4), so a tie can list more than three posters. Both rankings are published
the moment voting closes, so they can be announced at the ceremony (403 `poster_ranking_not_published` before). The response has no file URLs because it is cached.
Un-accepting a poster removes it from both rankings, and deleting a poster deletes its votes. The admin shows live counts.

CVs (`participant.CV`) are unique per user and event, and each edition collects its own: a CV is never carried
over to the next edition. `/api/cv/<event_id>/` reads (GET), uploads or replaces (PUT, multipart `file`: a PDF of at
most 5 MB) and withdraws (DELETE) the signed-in user's CV. Uploads close when the edition's `ending_date` is over in
Tehran (403 `cv_submission_closed`); withdrawing stays allowed. Files live under the private `cv/` prefix. Replacing
or deleting a CV, from the API, the admin or a deleted account, deletes the old file once the transaction commits
(`participant/signals.py`). Because the table is new, re-run `monitoring/postgres/roles.sql` after migrating.

Referrals: each participant has a `referral_code` (8 characters, created on the first `GET /api/referral/<event_id>/`,
which returns only `{code, referred_count}`, never who was referred). Checkout takes an optional `referral_code` and
stores the referrer on `PaymentRequest.referrer`; it never changes the price. It is ignored for add-on-only baskets and
once the payer is registered in the edition (the first referrer keeps the credit). Unknown and own codes are a 400
(`invalid_referral_code`, `self_referral`). The count is distinct payers of paid payments in the edition.

ID cards: `GET /api/id-card/<event_id>/` returns `{participant_id, first_name, last_name}` for a participant
registered in person in the edition (the same "In Person" mode check as the poster vote), and 404
`no_in_person_registration` for everyone else. The ID is `p` + the year of the edition's `starting_date` + the
participation id, zero-padded to four digits (`p20264844`). The printed badges carry the same IDs, so never change the
format. It is stable: a mode change moves the same `Participation` row, and a participant registered twice keeps the
first row's ID. The name is the profile snapshot taken at registration (`Participation.info`), falling back to the
current profile. Staff (`s…`) and guest (`g…`) IDs are assigned by hand and are not served.

Mode changes (`payment.ModeChange`, flow in `payment/mode_changes.py`): a registered participant can move their mode of
attendance to another open mode plan of the edition (for example online ↔ in-person) until the edition starts (Tehran
date, 403 `mode_change_closed` after that).
- **Switches:** the plan being left decides. `ParticipationPlan.allow_mode_upgrade` (to a dearer plan) and
  `allow_mode_downgrade` (to a cheaper or equal one) are both off until an organiser turns them on in the admin (403
  `mode_change_disabled`).
- **What was paid:** checkout records what the mode of attendance (`PaymentRequest.mode_paid`) and each add-on line
  (`PaymentRequestAddon.paid`) cost, discount included. Splitting the discount follows `pricing.allocate`: a fixed amount
  comes off the mode first, a percentage off every item alike. For orders that predate the snapshot, run
  `python manage.py snapshot_payment_prices --event <id> [--dry-run]` once after deploying. It splits the amount the
  payment service really charged, rescaling it if prices changed since, and it never overwrites a snapshot.
- **Price:** the change costs the new plan, minus what was paid towards the mode so far. A fixed-amount code never
  comes off twice, and the discount is reused without spending a use.
- **When in doubt, the organisers never lose.** A participant who loses out is put right by support, by hand.
  - **Price of the new plan:** the higher of the code's discount today and the share of the full price really paid
    (`pricing.cautious_mode_price`), never above the full price. This covers a code or price edited after payment.
  - **Order with no snapshot:** 409 `mode_change_needs_support`, rather than a guess.
  - **Add-on with no snapshot:** refunds nothing.
  - **Add-ons by default:** kept (`addons_on_mode_change` defaults to `keep`); refunding them is opt-in per plan.
  - **Discount codes:** a used code cannot be deleted (`PROTECT`), so its payments are never lost.
- **Free registrations:** one with a 100% code, or added by hand, pays the full difference.
- **Refund cap:** a credit is capped at what was paid towards the mode so far, so a free registration gets nothing back.
- **Frozen basis:** the pricing basis is set on the registration's first change.
- **No re-upgrade:** a registration that has been downgraded can never be upgraded again (403
  `upgrade_after_downgrade`). Otherwise down-and-back-up would keep what the cheaper plan came with, such as a
  SpotPlayer licence, for free.
- **Paid but deleted:** if an organiser deletes the registration while its upgrade is being paid, the change becomes
  `review` (paid, needs an organiser) instead of failing.
- **Add-ons:** the plan left behind decides what happens to its add-ons (`ParticipationPlan.addons_on_mode_change`):
  `keep` (the default), `refund` (they are removed and their recorded price is refunded), or `block` (400
  `addons_block_mode_change`).
- **Endpoints:** `POST /api/payment/mode-change/<event_id>/quote/ {plan}` prices the change.
  `POST /api/payment/mode-change/<event_id>/` requests it, and `GET` on the same URL lists the participant's changes.
- **Upgrade (money due):** it goes to the bank (`callback_url` is `PAYMENT_CALLBACK_URL/mode-change/<id>`). It applies
  once `GET /api/payment/verify/mode-change/<id>/` sees the payment confirmed.
- **Otherwise:** the change applies as soon as it is requested (the quote's `applies_immediately`). Asking the
  participant to confirm is the frontend's job. When money comes back the request needs `refund_card_number`
  (Luhn-checked), `refund_iban` (Sheba, mod-97-checked) and `refund_account_holder` (400 `refund_details_required`).
- **Refunds:** they are paid by hand. Organisers mark them in the admin (Mode changes → "Mark refund as paid"), with
  an optional bank reference. The API only ever returns the card's last four digits.
- **Locking:** every write locks the registration (by primary key alone; see `mode_registration`), and an unsettled bank payment blocks a new change (409
  `mode_change_pending`) until it settles. So a payment can never be lost to a later change.
- **Grafana:** `payment_modechange` has a column grant in `monitoring/postgres/roles.sql` that hides the bank details.

Streams (`skyroom.SkyroomEvent`) each point at exactly one `SubEvent` or `WorkshopSession` (a check constraint), and read
their title, description, speakers and times from it, so editing the session updates the stream. Session times are
Tehran wall-clock times (`EVENT_TIMEZONE`). The room can be joined from `start_tolerance` before the start until
`end_tolerance` after the end. The room and the plans that may join are chosen by hand in the admin, which rejects plans of
another edition (or another workshop) and a room already used at an overlapping time. `GET /api/skyroom/<event_id>/`
lists every stream of the edition the participant paid for, with `starts_at`, `ends_at`, `opens_at`, `closes_at` and
`speaker_profiles` (photo, designation, current organization);
`/api/skyroom/link/<id>/` returns a personal link inside that window, 403 `stream_not_open` / `stream_closed` outside it,
and 404 without a paid plan. `/api/skyroom/list/` (open streams only, old shape) is deprecated: remove it once the
frontend that reads `<event_id>/` is deployed. Migration `skyroom/0003` deleted the unlinked 10th-edition rows (one-way).

## Layout of an app

```
models.py                 data, plus small invariants (e.g. PaymentRecord.set_status)
serializers.py            request validation and response shapes
services.py               business flows: transactions, row locks, side effects (participant, payment)
pricing.py                pure functions, no database (payment)
gateway.py / client.py    one class per external service: timeouts, typed errors (payment, skyroom, spotplayer)
views.py                  thin: validate with a serializer, call a service, serialise the result
tests/                    one module per area, built on common.testing
```

## Conventions

- **Views stay thin.** Validation goes in serializers, flows in `services.py`. A view never calls `requests` or
  opens a transaction itself.
- **Permissions:** private by default (`IsAuthenticated` in settings). A public endpoint says `AllowAny` explicitly.
- **Queries:** every list view loads its relations with `select_related`/`prefetch_related`. Tests pin the count
  with `assertNumQueries`; it must stay constant as the list grows.
- **Errors:** they go through `drf_standardized_errors`, as `{ type, errors: [{ code, detail, attr }] }`. Give each
  error a specific `code`: the frontend branches on codes (`invalid` on a discount code means "unknown code").
  Integrations raise `common.exceptions.UpstreamError` (502), never a 400.
- **Integrations** (payment service, Skyroom, SpotPlayer) always pass `timeout=settings.INTEGRATION_TIMEOUT`, log
  failures without personal data, and raise `UpstreamError`.
- **Money:** prices are Rial integers. Payments change state only through `payment/services.py`, under
  `select_for_update(of=('self',))`, so a double callback can never register twice or release a discount twice.
  `status` is the source of truth; `paid` mirrors it for Metabase. Discount uses are claimed with a conditional
  `UPDATE`, never read-modify-write.
- **Auth:** JWT bearer tokens, with a 2h access token and a rotating 30-day refresh token, so a participant who
  visits at least once a month stays signed in. The frontend's `proxy.ts` depends on these lifetimes (its session
  cookie lasts as long as the refresh token) and on `/api/sign-in/refresh/`. Signing out POSTs the refresh token
  to `/api/sign-out/`, which blacklists it, so a copied session cookie cannot outlive the logout. Emails are compared case-insensitively,
  and a unique index on `lower(email)` (migration `participant/0014`; admin accounts without an email are exempt)
  allows one account per address. The legacy duplicates were merged on 2026-12-14. Reset links carry Django's signed
  `default_token_generator` token (nothing stored, expires after `PASSWORD_RESET_TIMEOUT`, dies once the password
  changes) and revoke the account's refresh tokens. New passwords go through `AUTH_PASSWORD_VALIDATORS`.
- **Rate limits:** sign-in, sign-up, password reset/change, checkout and CV uploads set `throttle_scope` and use
  the throttles in `common/throttling.py` (per client, plus per targeted email for credentials). Rates are in
  `REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']`, counters in Redis. Clients are told apart by the last
  X-Forwarded-For hop (`NUM_PROXIES=1`): nginx appends the visitor's address (from Cloudflare's CF-Connecting-IP)
  and the frontend relays that header on authenticated and mutating calls. Public content is never throttled,
  because the frontend's ISR fetches all come from one address. The throttles fail open if Redis is down.
- **API contract:** field names are snake_case, and the frontend mirrors them exactly in
  `types/*.api.type.ts`. Renaming or removing a field is a breaking change. Add the new field, migrate the
  frontend, and only then remove the old one.
- **Settings:** settings come from the environment (`WSS/settings.py`). A required variable uses
  `os.environ[...]`, which fails fast at import; an optional one uses `os.getenv(..., default)`. Document
  every new variable in `../.env.backend.example`.
- **Media:** media is stored on S3 through `common.storage.MediaStorage`. Files under `PUBLIC_PREFIXES` get
  unsigned URLs, which the bucket policy allows. Everything else (certificates, poster-session submissions, CVs) is
  private and gets a signed URL that expires. A new public upload folder goes into `PUBLIC_PREFIXES`; after that, run
  `python manage.py apply_bucket_policy [--dry-run]`. The bucket cannot be listed anonymously. The frontend's
  `next/image` allow-list and its `/files/[id]` route expect this host.
- **Image placeholders (BlurHash):** a model with image fields that the API serves inherits `common.models.BlurHashMixin`
  and declares `BLURHASH_FIELDS = {'image': 'image_blurhash'}` plus a `blurhash_field()` column per image. `save()`
  recomputes the hash from the upload in memory whenever the image changes, and a bad image never blocks the save (the
  hash stays empty). Serializers list the hash fields next to the image; the frontend turns them into `next/image`
  placeholders. Rows written without `save()` (`update`, `bulk_create`, loaddata) and rows that predate the feature are
  filled by `python manage.py backfill_blurhash [app.Model …] [--force] [--dry-run] [--workers N]`: idempotent, safe on a
  live site, exits non-zero if an image could not be read. Run it once after deploying the migration.
- **Migrations:** every model change ships with its migration in the same commit. Never edit an applied
  migration (the one exception so far makes `core/0009` tolerate an empty database, without changing its effect
  where it already ran). Data migrations must be reversible or explicitly documented as one-way.

## Running

```bash
docker compose -f ../compose.dev.yaml up -d --build backend   # http://localhost:8000 (starts postgres and redis)
docker compose -f ../compose.dev.yaml exec backend python manage.py migrate
docker compose -f ../compose.dev.yaml exec backend python manage.py createsuperuser
```

To run it natively, create a venv, run `pip install -r requirements.txt`, set `DB_HOST=localhost` and
`REDIS_URL=redis://localhost:6379/0`, then run `python manage.py runserver`.

Organizations, speakers' current organizations and careers are content, edited in the admin (Core → Organizations,
and the Career table on each speaker; logos are uploaded there too). To fill them in bulk, copy a JSON file into the
container and run `python manage.py load_careers <file> [--dry-run] [--replace]` (format in the command's docstring).
The file is not kept in the repository. It never overwrites what the admin set unless `--replace`.

## Tests

```bash
# Against the working tree, without rebuilding the image:
docker compose -f ../compose.dev.yaml run --rm --no-deps -v "$PWD:/app" backend python manage.py test
```

They need the dev Postgres (a test database is created and dropped) and Redis. External services are mocked
(`payment.services.PaymentGateway`, `payment.services.SpotPlayerClient`, `skyroom.views.SkyroomClient`). Uploads
go to `InMemoryStorage` through `override_settings(STORAGES=...)`; a test must never reach S3. Throttle rates are
patched with `common.testing.throttle_rates`, because DRF reads them once at import.

## Image

`Dockerfile` is multi-stage:

- **Build:** dependencies are installed in a venv on `python:3.12-slim`. `collectstatic` runs with inert
  placeholder env, so no secret is ever baked into the image.
- **Runtime:** a non-root `app` user, with only `libpq5` added.
- **Health:** the `HEALTHCHECK` hits `/api/health/`, which also checks Postgres.
- **gunicorn flags** come from `GUNICORN_CMD_ARGS`; override it per deployment instead of editing the image.

`staticfiles/` is build output: never commit it.
