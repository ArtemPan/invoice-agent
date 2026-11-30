# Invoice Agent

[![CI](https://github.com/ArtemPan/invoice-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ArtemPan/invoice-agent/actions/workflows/ci.yml)

**Live demo: [invoice-agent-jet.vercel.app](https://invoice-agent-jet.vercel.app)**. Try it as a guest, no sign-up needed. The server runs on a free plan and sleeps when idle, so the first visit can take up to a minute.

![A guest uploads an invoice with a wrong subtotal; the model reads it, the rules catch the error and the value is highlighted with the reason](docs/media/demo.gif)

Reads supplier invoices from PDF with an LLM, checks every number with plain rules, asks the model to look again when something does not add up, and stores the result in Postgres. Accuracy is measured on a generated test set with exact answers, so the numbers below are measured, not claimed.

A web app shows each document next to what was read from it, with the values that failed a check highlighted. Visitors can try it as a guest in one click.

Part of a larger accounts payable assistant: mailbox ingestion, price change alerts and human approval come next (see [Roadmap](#roadmap)).

## What it does

- **Reads invoices as they are.** Gemini reads the PDF directly, including scans, and returns a typed answer: the document kind and, for invoices, number, dates, parties, tax IDs, line items and totals.
- **Checks the arithmetic itself.** Quantity times price, the sum of lines, tax per line rate or at the rate printed in the totals, discounts taken off before tax, and the total. Tax rounded per line and tax rounded once are both accepted, because suppliers do both.
- **Repairs targeted mistakes.** When a rule fails, the model gets the document again with its previous answer and the exact problems ("line 3: 3 × 75.00 is 225.00, the invoice says 250.00"). One repair at most; what remains goes to review.
- **Rejects what is not an invoice.** Quotes, credit notes and newsletters are recognised and set aside instead of becoming bad data.
- **Never loses money to floats.** Amounts are strings in the model's schema, `Decimal` in the code and `NUMERIC` in the database.
- **Queues work safely.** Uploads return straight away; a worker claims documents with `SELECT ... FOR UPDATE SKIP LOCKED`, so several instances never process the same file, and interrupted work goes back to the queue on restart.
- **Shows its work.** The web app draws the PDF beside the extracted fields and highlights the exact value a rule disagreed with, for example the third line's amount or the total.
- **Takes invoices by email.** Every user gets a personal address on one shared Gmail inbox, such as `invoice.agent.artem+k7f2m9q4xz@gmail.com`. Forwarded PDFs are queued like uploads, and the page shows what arrived and what happened to it.
- **Remembers what came before.** An invoice number already received from the same supplier is flagged as a possible duplicate, and an item that costs 5% or more than on the supplier's previous invoice is flagged as a price increase. A prices page lists every change.
- **Answers questions about your invoices.** "Which invoices need my attention?", "How much did we spend per supplier in November?", "What got more expensive?" The model picks from five fixed tools that look up and add up the user's own invoices in code, so every amount in an answer is exact and links back to the invoices it came from.
- **Lets a person finish the job.** Every field and line can be corrected in the browser and is checked again on save; invoices that pass can be approved and exported to CSV, one row per line.
- **Runs as a public demo for free.** Guests start with seven worked examples and three uploads; members sign in with email and password. Per-user and app-wide daily limits keep visitors from using up the Gemini free quota.

## Evaluation

Measured on 29 November 2026 with `gemini-3.5-flash-lite` on the free tier, prompt v3 ([full report](docs/evaluation/2026-11-29-gemini-3.5-flash-lite.md)):

| Metric | Result |
| --- | --- |
| Fields extracted correctly | 99.8% (1834 of 1838) |
| Invoices with every field correct | 41 of 44 |
| Final status as expected | 47 of 47 |
| Document type recognised (invoice, credit note, other) | 47 of 47 |
| Invoices with a deliberate error sent to review | 5 of 5 |
| Technical failures | 0 |
| Median time per document | 12 s on the free tier |
| Estimated cost per 100 documents at list prices | $0.20 |

Every amount, quantity, rate and date was read correctly. The four wrong fields are text: a zero read as the letter O in two postcodes (`L0 5HG` as `Lo 5HG`), and on one scan the supplier `Brunswijk` read as `Brunswick`, in its name and email. None of them changes a status or a number.

How the numbers got here, each step found by the evaluation itself:

| Run | What changed | Errors caught | Statuses right |
| --- | --- | --- | --- |
| [28 November](docs/evaluation/2026-11-28-gemini-3.5-flash-lite.md), prompt v1, 40 documents | | 3 of 4 | 39 of 40 |
| 29 November, prompt v2, 45 documents | the tax rule falls back to the rate in the totals and asks the model again when it finds no rate; discounts are modelled; five invoices with discounts added | 5 of 5 | 43 of 45 |
| [29 November](docs/evaluation/2026-11-29-gemini-3.5-flash-lite.md), prompt v3, 47 documents | the prompt explains continental number formats, where `2.357` means 2357; the model had read two German quantities as 2.357 and 1.876 | 5 of 5 | 47 of 47 |

The v1 miss was a UK VAT invoice whose line rates the model left out, so the old tax rule had nothing to compare with and a deliberately wrong tax passed. The v2 misses were valid invoices sent to review because of the German quantities: the line rule caught the wrong numbers, so nothing was stored wrong, but a person would have had to look.

A comparison with `gemini-3.5-flash` is not in yet: its free tier allows 20 requests a day and a full run needs about 45. Because the evaluation caches every successful answer, running `make eval model=gemini-3.5-flash` on three consecutive days completes it without repeating any request.

Full reports with per-field accuracy and every mistake: [docs/evaluation](docs/evaluation).

The test set has 47 fictional documents made by [`tools/invoice-factory`](tools/invoice-factory): 35 regular invoices across five layouts and six countries, four of them with a discount and one a later invoice from an earlier supplier at higher prices, 5 with a deliberate arithmetic error, 4 image-only scans with tilt and noise, one of them a copy of an invoice already in the set, and 3 documents that are not invoices. Layouts differ in date formats (`03/11/2026`, `11/03/2026`, `3 November 2026`, `03.11.2026`), number formats (`£1,234.56`, `1.234,56 €`), where tax is shown and how long the invoice is (up to two pages). The ground truth is generated first and the PDF rendered from it, so every expected value is exact.

## How it works

```
browser ──▶ Next.js on Vercel ──/api/*──▶ FastAPI on Render ──▶ Postgres on Neon

POST /documents ──▶ documents table (queued) ──▶ worker ──▶ extraction graph ──▶ invoices, line_items, issues
                                                              │
        ┌─────────────────────────────────────────────────────┘
        ▼
      read ──▶ normalise ──▶ validate ──▶ finish (valid / needs review)
        │                        │
        │ not an invoice         │ errors on the first attempt
        ▼                        ▼
     rejected                 repair ──▶ normalise
```

- **read**: one Gemini call with the PDF and a JSON response schema built from a Pydantic model.
- **normalise**: turns the model's strings into a strict, frozen `Invoice` and reports unreadable or missing fields with their path, for example `line_items[1].unit_price`.
- **validate**: pure functions, one file per rule, in `invoices/rules`.
- **repair**: the same reader with feedback; the graph is LangGraph, so phase 2 can pause it for approval and resume from a checkpoint.

Everything outside `extraction/graph.py` sees a plain `ExtractionPipeline.run(document, today)`.

The browser only ever talks to the web app, which forwards `/api/*` to the API. That keeps the session cookie on the web app's own domain, so it is a first-party `HttpOnly` cookie rather than a third-party one that browsers block ([decision 6](docs/decisions/0006-cookie-sessions-behind-a-same-site-proxy.md)).

## Running it

Requirements: [uv](https://docs.astral.sh/uv/), Node.js 22 with pnpm, Docker, and a Gemini API key from Google AI Studio (the free tier is enough).

```bash
cp .env.example .env          # add GEMINI_API_KEY
make install
make up                       # Postgres and the API in Docker, migrations included
make showcase                 # process the seven examples every guest starts with
make web                      # http://localhost:3000
```

Or run the API on your machine instead of Docker: `make db migrate run` (API docs at http://localhost:8000/docs).

| Endpoint | |
| --- | --- |
| `POST /auth/guest` | start a guest session with the examples copied in |
| `POST /auth/register`, `/auth/login`, `/auth/logout` | members; registering as a guest keeps the guest's documents |
| `GET /auth/me` | the current user and the uploads left |
| `POST /documents` | upload a PDF; `202` for a new file, `200` for one already seen, `429` over a limit |
| `GET /documents` | the user's documents of every status, filter by `status`, cursor pagination |
| `GET /documents/{id}` | status, issues, token usage and the extracted invoice |
| `GET /documents/{id}/file` | the original PDF |
| `DELETE /documents/{id}` | delete a document, for example a duplicate |
| `PUT /documents/{id}/invoice` | save a corrected invoice; the rules run again and the status follows |
| `POST /documents/{id}/approve` | approve an invoice with no errors; warnings such as a price increase can be approved anyway |
| `GET /invoices` | the user's invoices, filter by `status` and `supplier` |
| `POST /chat` | ask a question about the user's invoices; returns the answer, the tools used and the invoices behind it |
| `GET /inbox` | the user's email address and the last messages received |
| `POST /inbox/check` | read the mailbox now instead of waiting for the next minute |
| `GET /prices/changes` | every unit price that changed between two invoices from one supplier |
| `GET /invoices/export.csv` | the user's invoices as CSV, one row per line, filter by `status` |
| `GET /health` | database check, no session needed |
| `GET /live` | answers without the database, for uptime monitors |

Everything except `/health`, `/live` and `/auth/*` needs a session, and every user sees only their own documents.

From the command line:

```bash
uv run invoice-agent extract data/samples      # process a file or a folder, print a table
make samples                                   # regenerate the test set (byte-identical for a seed)
make eval                                      # evaluate the model and write a report
make api-types                                 # regenerate the web app's types from the API schema
```

Evaluation caches model answers by file, model and prompt version, so changing the scoring never spends quota twice.

## Deploying the demo

Everything runs on free tiers ([decision 7](docs/decisions/0007-free-hosting-and-files-in-postgres.md)):

1. **Neon:** create a project in AWS Frankfurt (the API runs there too) and copy the direct (not pooled) connection string. The API converts the `postgresql://...?sslmode=require` form for asyncpg itself.
2. **Render:** create a Blueprint from this repository. `render.yaml` describes the service; fill in `DATABASE_URL`, `GEMINI_API_KEY` and `ALLOWED_ORIGINS` (a JSON list with the web app's address, for example `["https://invoice-agent.vercel.app"]`). Migrations run when the container starts.
3. **Showcase:** run `DATABASE_URL=<neon url> uv run invoice-agent seed-showcase --replace` once from your machine.
4. **Mail (optional):** create a Gmail account, turn on two-step verification, create an app password and set `MAILBOX_ADDRESS` and `IMAP_PASSWORD` on Render. Without them the mail feature stays off.
5. **Vercel:** import the repository with `apps/web` as the root directory and set `API_URL` to the Render address.

Render's free service sleeps after 15 minutes without traffic; the landing page says so while it wakes up. To keep it awake, point a free uptime monitor such as UptimeRobot at `/live` every five minutes: it does not wake the database, so Neon's free hours last the month.

## Project layout

```
apps/api/src/invoice_agent/
  accounts/       users, sessions, passwords, guest and member flows
  invoices/       domain models, rules, money, upload limits, document service, processor, worker
  extraction/     model output schema, normalisation, LangGraph nodes and routing
  llm/            reader protocol, Gemini reader, retries, throttling, prompts
  storage/        SQLAlchemy tables, repositories, files in Postgres, pagination
  mail/           shared inbox: addresses, parsing, IMAP IDLE watcher, turning mail into uploads
  chat/           the tools the assistant can call, the tool loop and question limits
  maintenance/    hourly clean-up of expired guests, sessions, unused files and old mail
  api/            FastAPI app, routes, schemas, cookies, origin check, error handling
  cli/            extract, evaluate, seed-showcase and openapi commands
  evaluation/     ground truth, field comparison, metrics, report
apps/api/tests/   mirrors the source tree
apps/web/src/
  app/            Next.js routes: landing, sign in, documents, document detail
  features/       auth, documents, invoice view and editor, prices, inbox, chat, server wake-up, app shell
  api/            typed client and types generated from the API schema
  components/ui/  buttons, cards, alerts
tools/invoice-factory/   test set generator
data/samples/     47 PDFs with ground truth
docs/             specs, decisions, evaluation reports
```

## Design decisions

1. [One repository, uv workspace](docs/decisions/0001-monorepo-with-uv-workspace.md)
2. [Gemini behind a small interface](docs/decisions/0002-gemini-behind-an-interface.md)
3. [Separate models for model output and for the domain](docs/decisions/0003-separate-model-output-and-domain-models.md)
4. [A job queue in Postgres](docs/decisions/0004-postgres-backed-job-queue.md)
5. [One read per document, one repair at most](docs/decisions/0005-single-read-with-repair.md)
6. [Cookie sessions behind a same-site proxy](docs/decisions/0006-cookie-sessions-behind-a-same-site-proxy.md)
7. [Free hosting, with files in Postgres](docs/decisions/0007-free-hosting-and-files-in-postgres.md)
8. [Mail through one Gmail inbox with plus addresses](docs/decisions/0008-mail-through-one-gmail-inbox.md)
9. [Chat through fixed tools, not generated SQL](docs/decisions/0009-chat-through-fixed-tools.md)

## Tests

```bash
make db
make check        # Ruff, Pyright in strict mode, pytest
make web-check    # ESLint, TypeScript, Vitest
cd apps/web && pnpm e2e   # Playwright, against the local stack with the showcase seeded
BASE_URL=https://invoice-agent-jet.vercel.app pnpm e2e   # the same journey against the live demo
```

API: 196 tests (plus 44 for the test set generator). Rules, parsing and scoring are tested as pure functions; the graph runs against a fake reader; repositories, the queue, accounts and the API run against a real Postgres database, each test inside a transaction that is rolled back. Concurrency is tested for real: two workers never claim one document, two simultaneous uploads of one file create one record, and the command line waits for the worker instead of processing a document twice. Access is tested from the outside: one user cannot read, list or download another user's documents. No test calls Gemini.

Web: unit tests for formatting money without floats, issue highlighting, the upload errors and the guest banner, and one browser test for the whole visitor journey. CI also fails when the TypeScript types fall behind the API schema.

## Limitations

- No password reset or email verification yet; both need an email provider and come with phase 3.
- English-language invoices in USD, EUR and GBP. Other currencies are reported as unreadable.
- One discount on the whole invoice is modelled. Several discounts, surcharges or deposits in the totals are not, so such an invoice fails the total check and goes to review.
- An invoice that charges tax without printing any rate cannot be checked and always goes to review.
- Model answers are not fully deterministic even at temperature 0, so single runs vary by a field or two.
- Files are stored in Postgres behind a small interface, ready to be swapped for object storage when volume grows.
- The test set is generated. It covers layout, formats and scans well, but real supplier documents are messier; the evaluation command works on any folder of PDFs with ground truth files.

## Roadmap

- **Phase 2:** mailbox ingestion, duplicates and price changes are in; pausing the graph for human approval is still to come.
- **Phase 3:** corrections fed back into the evaluation set, approval rules per supplier and amount, password reset.
- **Phase 4:** the chat is in; next are answers that act, such as approving a reviewed invoice from the conversation with a confirmation step.

All companies and people in the samples are fictional.
