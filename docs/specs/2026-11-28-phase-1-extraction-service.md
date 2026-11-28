# Phase 1: invoice extraction service

Status: approved design, 28 November 2026

## Goal

A service that reads supplier invoices in PDF form, extracts structured data with an LLM, checks the numbers with deterministic rules and stores the result in Postgres. It ships with a generated test set and an evaluation command that reports extraction accuracy, so quality is measured rather than claimed.

Phase 1 is the foundation for the later phases:

| Phase | Scope |
| --- | --- |
| 1 (this spec) | extraction pipeline, validation rules, Postgres, minimal HTTP API, CLI, test set, evaluation |
| 2 | mailbox ingestion, duplicate detection, price change alerts, human approval through LangGraph interrupts |
| 3 | Next.js dashboard with review and approval, authentication |
| 4 | chat over invoice data through tool calls |

## Scope

In scope:

- English-language invoices in USD, EUR and GBP from US, UK and EU suppliers
- PDF input, including image-only PDFs (scans)
- Gemini as the only model provider, behind an interface
- Python 3.15 backend: FastAPI, LangGraph, Pydantic, SQLAlchemy 2.0 (async) with asyncpg, Alembic
- A database-backed job queue inside the API process
- CLI commands `extract` and `evaluate`
- A deterministic generator of fictional invoices with ground truth

Out of scope for phase 1:

- email, duplicate detection across invoices, price history
- authentication (the service runs locally; the README states this)
- web interface
- credit notes, receipts and other document types beyond recognising and rejecting them
- languages other than English, currencies other than USD, EUR and GBP
- deployment

## Repository layout

```
invoice-agent/
  apps/
    api/
      pyproject.toml
      Dockerfile
      src/invoice_agent/
        invoices/        domain models, validation rules, application services
        extraction/      LangGraph pipeline
        llm/             DocumentReader interface, Gemini and fake implementations
        storage/         tables, repositories, file store, job queue
        api/             FastAPI app, routes, request and response schemas
        cli/             command line entry points
        evaluation/      ground truth comparison and reports
        config.py
      tests/             mirrors src/invoice_agent
      migrations/        Alembic
  tools/
    invoice-factory/     test set generator, separate package
  data/
    samples/             generated PDFs and ground truth JSON
  docs/
    decisions/           short architecture decision records
    specs/
    evaluation/          generated accuracy reports
  pyproject.toml         uv workspace with apps/api and tools/invoice-factory
  uv.lock
  docker-compose.yml     Postgres 17 and the API
  Makefile
  .github/workflows/ci.yml
  .env.example
  README.md
```

`apps/web` is not created until phase 3.

Conventions:

- Modules are grouped by domain concept, not by technical layer.
- One responsibility per file; a file that needs scrolling to understand is split.
- No code comments; names and structure carry the meaning.
- External services (model, database, file storage) are reached only through small interfaces.
- Tests mirror the source tree.
- Every decision that a reviewer might question gets a short record in `docs/decisions/`.

Tooling:

- uv workspace, one lock file. The invoice factory depends on the API package for the domain models; the API does not depend on the factory.
- Ruff for linting and formatting, Pyright in strict mode, pytest.
- `Makefile` targets: `up`, `down`, `migrate`, `test`, `lint`, `typecheck`, `samples`, `eval`.
- CI runs lint, type checks and tests against a Postgres service container. CI never calls Gemini.
- Secrets live in `.env`, which is ignored by git; `.env.example` lists every variable.

## Domain model

Two models with a single conversion between them.

`ExtractedInvoice` is the shape the model is asked to return. Its JSON schema is sent to Gemini as the response schema. Monetary values and quantities are strings, so no value passes through a binary float. Dates are strings in ISO format.

`Invoice` is the domain model used everywhere else:

```
Invoice
  invoice_number    str
  issue_date        date
  due_date          date | None
  currency          Currency (USD, EUR, GBP)
  purchase_order    str | None
  supplier          Party
  customer          Party
  line_items        list[LineItem]
  subtotal          Decimal
  tax_total         Decimal
  total             Decimal

Party
  name              str
  address           str | None
  tax_id            str | None
  email             str | None

LineItem
  description       str
  quantity          Decimal
  unit_price        Decimal
  amount            Decimal
  tax_rate          Decimal | None   percent, for example 20
```

`normalise(extracted) -> Invoice | list[Issue]` is the only place where model output becomes domain data. Values that cannot be parsed become issues rather than exceptions.

Document kinds returned by the model: `invoice`, `credit_note`, `other`. Only `invoice` continues through the pipeline.

## Validation rules

Each rule is a pure function in its own module under `invoices/rules/`, taking an `Invoice` and returning a list of `Issue`.

| Rule | Check | Severity |
| --- | --- | --- |
| `line_amounts` | quantity multiplied by unit price equals line amount | error |
| `subtotal` | sum of line amounts equals subtotal | error |
| `tax` | tax computed from line rates equals tax total, when rates are present | error |
| `total` | subtotal plus tax total equals total | error |
| `dates` | due date is not before issue date | error |
| `dates` | issue date is not in the future | warning |

Required fields (invoice number, supplier name, at least one line, the amounts) are enforced by the `Invoice` model itself; when the model output lacks them, `normalise` reports `missing_field` issues instead of building an invoice. The rules only check arithmetic and dates. Tax is accepted when it matches either rounding per line or rounding once for the invoice, since suppliers use both.

Arithmetic uses `Decimal` with `ROUND_HALF_UP` to two places. A difference of up to 0.01 in the invoice currency passes.

`Issue` fields: `code`, `severity` (`error` or `warning`), `field` (a path such as `line_items[2].amount`), `message`.

Document statuses:

| Status | Meaning |
| --- | --- |
| `queued` | stored, waiting for the worker |
| `processing` | taken by the worker |
| `valid` | extracted, no issues |
| `needs_review` | extracted, warnings only, or errors left after the repair attempt |
| `rejected` | not an invoice |
| `failed` | technical failure after retries; can be reprocessed |

## Extraction pipeline

A LangGraph state graph:

```
read ──▶ normalise ──▶ validate ──▶ done
  │                       │
  │ not an invoice        │ errors on first attempt
  ▼                       ▼
rejected               repair ──▶ normalise
```

- `read` sends the PDF to the model once and receives the document kind and, for invoices, the fields. Classification and extraction share one call to halve quota use and latency.
- `normalise` converts `ExtractedInvoice` to `Invoice`.
- `validate` runs every rule.
- `repair` sends the PDF again with the previous answer and the list of issues, asking the model to re-read the fields involved. At most one repair per document.
- Final status follows the table above.

Graph state: document (bytes, file name, sha256), kind, extracted payload, invoice, issues, attempt number, status.

The graph runs without a checkpointer in phase 1. Phase 2 adds the Postgres checkpointer for human approval.

### Model interface

```python
class DocumentReader(Protocol):
    async def read(self, document: Document, feedback: list[Issue] | None = None) -> ReadResult: ...
```

- `GeminiReader` uses the `google-genai` SDK, sends the PDF inline with a response schema, and reports token usage. The model name comes from settings; Flash and Flash-Lite are both supported.
- `FakeReader` returns prepared results from JSON fixtures for tests.
- The prompt lives in a versioned text file; its version is part of the evaluation cache key.

Technical errors (HTTP 429, timeouts, network errors) are retried up to three times with exponential backoff and jitter. After that the document is marked `failed` with the error message stored.

## Storage

Tables:

| Table | Columns |
| --- | --- |
| `documents` | id (uuid), filename, sha256 (unique), size_bytes, storage_key, status, attempts, error, model_version, input_tokens, output_tokens, raw_output (jsonb), created_at, processed_at |
| `invoices` | id, document_id (unique), invoice_number, supplier and customer fields, currency, issue_date, due_date, subtotal, tax_total, total |
| `line_items` | id, invoice_id, position, description, quantity, unit_price, amount, tax_rate |
| `issues` | id, document_id, position, code, severity, field, message |

- The model output, model version and token counts belong to the document, not the invoice: a document that needs review or was rejected has no invoice row but its model output must still be inspectable.
- The Postgres service listens on host port 5433, so it can run next to another local Postgres on 5432.
- Money columns are `NUMERIC(14, 2)`; quantity and unit price are `NUMERIC(14, 4)`.
- PDFs are stored on disk under a configurable directory through a `FileStore` interface; the database keeps the key.
- Repositories expose domain operations (`add_document`, `claim_next_queued`, `save_result`, `get_document`, `list_invoices`) and hide SQL from services.

### Job queue

Uploads only store the file and insert a `queued` document. A worker started in the FastAPI lifespan claims documents with `SELECT ... FOR UPDATE SKIP LOCKED`, sets `processing`, runs the graph and saves the result. Concurrency is limited to two documents at a time to respect the free Gemini rate limits. On start-up, documents left in `processing` by a crash return to `queued`.

## HTTP API

| Method | Path | Behaviour |
| --- | --- | --- |
| `POST` | `/documents` | multipart PDF up to 10 MB, checked by content signature. New file: `202` with id and status. Same sha256 as an existing document: `200` with that document |
| `GET` | `/documents/{id}` | status, issues and invoice when available; `404` if unknown |
| `GET` | `/invoices` | filters `status` and `supplier`, cursor pagination |
| `GET` | `/health` | database connectivity |

Routes call application services; services call repositories and the queue; nothing below the routes knows about HTTP. Dependencies (session, settings, reader, file store) are provided through `Depends`.

Errors use a single JSON shape: `{"error": {"code": "...", "message": "..."}}`.

## CLI

- `invoice-agent extract PATH`: processes a file or every PDF in a folder synchronously through the same services and stores the results.
- `invoice-agent evaluate [--model NAME]`: runs the test set through the graph in memory and writes a report.

## Test set generator

`tools/invoice-factory`, run with `make samples`.

- Ground truth is generated first as an `Invoice`, then rendered, so expected values are exact.
- Faker supplies fictional companies, addresses and tax identifiers (US EIN, UK VAT, EU VAT), items, quantities and prices.
- Jinja2 templates render HTML; Playwright for Python prints PDF.
- Five templates: classic, modern, minimal table, US "Bill To", UK VAT invoice.
- Variation: date formats (`11/03/2026`, `03/11/2026`, `3 Nov 2026`), currency symbols, tax per line or as a total, shipping as a line, multi-page invoices.
- A fixed seed makes output reproducible.

Set of 40 documents:

| Count | Kind | Expected outcome |
| --- | --- | --- |
| 30 | regular invoices across all templates | `valid`, all fields correct |
| 4 | invoices with deliberate arithmetic errors | `needs_review` with the expected issue codes |
| 3 | image-only PDFs with slight rotation and noise | `valid` |
| 3 | non-invoices: a quote, a credit note, a newsletter | `rejected` |

Each document has a ground truth JSON file next to it with the expected status, issue codes and invoice. Everything in `data/samples` is committed.

## Evaluation

`invoice-agent evaluate` reports:

- accuracy per field and the share of invoices extracted with every field correct
- line item accuracy, with lines matched by position
- classification accuracy on the non-invoices
- detection of the deliberately broken invoices
- the number of invoices fixed by the repair step
- median and 95th percentile processing time
- tokens used and estimated cost per 100 invoices at list prices

Comparison: strings ignore case and surrounding or repeated whitespace; dates and amounts must match exactly.

Model responses are cached on disk keyed by file sha256, model name and prompt version, so changes to scoring do not spend quota. The cache directory is ignored by git.

Reports are written to `docs/evaluation/<date>-<model>.md`. The README shows a comparison table for Flash and Flash-Lite.

## Testing

| Area | Approach |
| --- | --- |
| rules, normalisation, scoring | unit tests on pure functions |
| pipeline | graph tests with `FakeReader`, including repair, rejection and technical failure |
| repositories and queue | against a real Postgres database |
| API | `httpx.AsyncClient` against the app with a real database and `FakeReader` |
| generator | rendered PDFs exist, ground truth validates against the domain model, output is stable for a seed |

No test calls Gemini.

## Definition of done

- `make up && make migrate` starts Postgres and the API; uploading a sample through `POST /documents` ends with a stored invoice.
- `make test`, `make lint` and `make typecheck` pass locally and in CI.
- `make samples` regenerates the 40 documents identically.
- `make eval` produces a report for Flash and Flash-Lite, and the README shows the results.
- The README explains the architecture, how to run the project, the evaluation results and the limitations.
- Decision records exist for the monorepo, Gemini, the two-model design, the database-backed queue and the single-call read with repair.
