# Web app and public demo

Status: approved 28 November 2026. Follows [phase 1](2026-11-28-phase-1-extraction-service.md) and comes before mailbox ingestion, which moves to phase 2 unchanged.

## Goal

Anyone with the link can try the extraction service in a browser without installing anything: start as a guest in one click, see worked examples, upload a few of their own PDFs and look at the result next to the document. People who want to keep their data create an account with email and password.

The demo runs on free tiers only and protects the Gemini free quota from being used up by visitors.

## Non-goals

- Password reset and email verification. Both need an email provider and a domain; they come with the dashboard work in phase 3.
- Editing or approving invoices in the browser. The detail page is read-only.
- Teams, roles and sharing between users.
- Social login.

## Hosting

| Part | Service | Why |
| --- | --- | --- |
| `apps/web` | Vercel, Hobby | Next.js host, free for personal projects |
| `apps/api` | Render, free web service | Runs the existing Docker image; sleeps after 15 minutes without requests and wakes in about a minute |
| Postgres | Neon, free plan | 1 GB, scales to zero, does not expire |
| PDF files | Postgres table | Render's disk is wiped on every restart; keeping files in the database avoids a fourth service and a card on file |

The browser talks only to the web app. Next.js rewrites `/api/*` to the API, so the session cookie belongs to the web app's own domain. Calling the API on another domain directly would make it a third-party cookie, which Safari and Chrome block.

The worker keeps running inside the API process. When Render puts the service to sleep, documents being processed are returned to the queue on the next start, as they already are after any restart.

The landing page calls `/api/health` as soon as it opens and shows that the server is starting while Render wakes it up.

## Accounts

### Kinds

- `guest`: created by "Try without signing up"; no email or password; deleted with all its documents 7 days after creation.
- `member`: email and password.
- `system`: owns documents created by the command line and the showcase examples; cannot sign in. Two fixed accounts exist from the migration onwards: `cli` and `showcase`.

A guest who registers becomes a member in place and keeps their documents.

### Sessions

- A random 256-bit token, sent as the `session` cookie: `HttpOnly`, `SameSite=Lax`, `Secure` outside local development, `Path=/`.
- The database stores only the SHA-256 of the token, so a leaked database does not give working sessions.
- Members get 30 days, guests 7 days (the guest's lifetime). Signing out deletes the session.

### Passwords

- Argon2id with the library defaults, hashed in a worker thread so the event loop is not blocked.
- 8 to 128 characters, no other composition rules.
- Emails are stored lower-cased and trimmed and must be unique among members.

### Protection

- After 10 failed sign-ins for one email within 15 minutes, further attempts for that email are refused for the rest of the window.
- A sign-in for an unknown email still verifies against a fixed hash, so response time does not reveal which emails are registered.
- Requests that change state are refused when the `Origin` header is present and not in the configured list. With `SameSite=Lax` this closes cross-site request forgery.
- Another user's document answers 404, the same as a document that does not exist.

## Quota protection

| Limit | Value |
| --- | --- |
| Uploads per guest, in total | 3 |
| Uploads per member, per rolling 24 hours | 20 |
| Uploads across the whole app, per rolling 24 hours | 300 |
| File size | 4 MB in the demo (Vercel's proxy limit is 4.5 MB), 10 MB locally |

- Only uploads that create a new document count. Uploading a file the user already has returns that document, as before.
- System accounts have no limits.
- A refused upload answers `429` with `upload_limit_reached` or `demo_limit_reached` and a message that says when to come back.
- The upload page tells visitors not to upload confidential documents, because the demo uses the Gemini free tier, where Google may use content to improve its products.

## Showcase

`invoice-agent seed-showcase <pdf>...` processes a handful of samples once with the real model and stores them under the `showcase` account. Every new guest receives copies of those documents and results, marked as samples. Copying does not call Gemini and does not count against any limit. The chosen samples cover a valid invoice from each currency, an invoice with a wrong total, a scan and a document that is not an invoice.

## Files in Postgres

`stored_files(key, content, size_bytes, created_at)` behind the existing `FileStore` interface. Keys stay content-addressed (`<sha256>.pdf`), so a file uploaded by many users and every showcase copy is stored once. `LocalFileStore` and the `storage_dir` setting go away.

## Housekeeping

A background loop in the API runs every hour: delete expired guests (their documents go with them through the foreign key), expired sessions, failed sign-in records older than a day, and stored files that no document refers to and that are older than an hour.

## API changes

New:

| Endpoint | |
| --- | --- |
| `POST /auth/guest` | start a guest session with the showcase copied in |
| `POST /auth/register` | create a member, or turn the current guest into one |
| `POST /auth/login` | sign in |
| `POST /auth/logout` | sign out |
| `GET /auth/me` | current user and upload allowance |
| `GET /documents` | the user's documents of every status, newest first, filter by status, cursor pagination |
| `GET /documents/{id}/file` | the original PDF, inline |

Changed: every documents and invoices endpoint requires a session (`401 not_authenticated` without one) and sees only the user's own documents. `GET /health` stays public.

New error codes: `not_authenticated` 401, `invalid_credentials` 401, `email_taken` 409, `too_many_attempts` 429, `upload_limit_reached` 429, `demo_limit_reached` 429, `forbidden_origin` 403.

The web app's TypeScript types are generated from the API's OpenAPI schema and committed; CI fails when they are out of date.

## Web app

Next.js 16 with the App Router, TypeScript, Tailwind CSS 4 and a handful of small components of its own. Data fetching on the client with TanStack Query through a typed client generated from the OpenAPI schema; documents still in the queue are polled every two seconds. The PDF is drawn page by page with pdf.js, because mobile browsers do not show PDFs inside a frame.

Pages:

1. `/`: what the system does, the measured accuracy, "Try without signing up", "Sign in".
2. `/login` and `/register`.
3. `/documents`: drop zone for PDFs, the documents table with status filters, the remaining allowance. Guests see a banner with uploads left, when their data expires and a link to create an account.
4. `/documents/[id]`: the PDF on the left, drawn with pdf.js; on the right the status, the issues, parties, dates, line items and totals. Each issue's `field` path (for example `line_items[2].amount`) highlights the matching value. Model, tokens and processing time at the bottom.

Signed-out visitors who open a page that needs a session go to `/`.

## Testing

- API: the same style as phase 1, against a real Postgres. Sign-in, guest upgrade, lockout, cookie flags, ownership (one user cannot read, list or download another user's documents), every limit, origin check, showcase copying and housekeeping.
- Web: Vitest and Testing Library for the issue highlighting, formatting, the upload states and the guest banner; one Playwright test for the main path (guest, example with an error, registration, sign out and back in) against a local stack with the showcase seeded. It makes no model calls.
- CI runs the API suite, the web lint, type check, unit tests and build, and the check that the generated types are current. The Playwright test runs locally, because the showcase needs real model output.

## Configuration

New settings: `cookie_secure`, `allowed_origins`, `guest_upload_limit`, `member_daily_upload_limit`, `daily_upload_cap`, `housekeeping_interval_seconds`. `DATABASE_URL` accepts the `postgresql://...?sslmode=require` form that Neon gives and is converted for asyncpg. The container listens on `$PORT` when the host sets it.
