# Invoice Agent

[![CI](https://github.com/ArtemPan/invoice-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ArtemPan/invoice-agent/actions/workflows/ci.yml)

Reads supplier invoices from PDF with an LLM, checks every number with plain rules, asks the model to look again when something does not add up, and stores the result in Postgres. Accuracy is measured on a generated test set with exact answers, so the numbers below are measured, not claimed.

Phase 1 of a larger accounts payable assistant: mailbox ingestion, price change alerts, human approval and a dashboard come next (see [Roadmap](#roadmap)).

## What it does

- **Reads invoices as they are.** Gemini reads the PDF directly, including scans, and returns a typed answer: the document kind and, for invoices, number, dates, parties, tax IDs, line items and totals.
- **Checks the arithmetic itself.** Quantity times price, the sum of lines, tax per line rate, subtotal plus tax. Tax rounded per line and tax rounded once are both accepted, because suppliers do both.
- **Repairs targeted mistakes.** When a rule fails, the model gets the document again with its previous answer and the exact problems ("line 3: 3 × 75.00 is 225.00, the invoice says 250.00"). One repair at most; what remains goes to review.
- **Rejects what is not an invoice.** Quotes, credit notes and newsletters are recognised and set aside instead of becoming bad data.
- **Never loses money to floats.** Amounts are strings in the model's schema, `Decimal` in the code and `NUMERIC` in the database.
- **Queues work safely.** Uploads return straight away; a worker claims documents with `SELECT ... FOR UPDATE SKIP LOCKED`, so several instances never process the same file, and interrupted work goes back to the queue on restart.

## Evaluation

Measured on 28 November 2026 with `gemini-3.5-flash-lite` on the free tier ([full report](docs/evaluation/2026-11-28-gemini-3.5-flash-lite.md)):

| Metric | Result |
| --- | --- |
| Fields extracted correctly | 99.7% (1520 of 1525) |
| Invoices with every field correct | 35 of 37 |
| Final status as expected | 39 of 40 |
| Document type recognised (invoice, credit note, other) | 40 of 40 |
| Invoices with a deliberate error sent to review | 3 of 4 |
| Technical failures | 0 |
| Median time per document | 12 s on the free tier |
| Estimated cost per 100 documents at list prices | $0.18 |

What the run found:

- On one scan the model read the postcode `L0 5HG` as `Lo 5HG`, the classic zero and letter O confusion.
- On one UK VAT invoice the model left out the line tax rates, so the tax rule had nothing to check and a deliberately wrong tax total passed. This is the one wrong final status, and it is listed under [Limitations](#limitations).
- In an earlier run the model read a German-format quantity `2.357` as 2.357 instead of 2357. The line rule caught it (quantity times price did not match the amount) and the invoice went to review instead of being stored wrong, which is exactly what the rules are for.

A comparison with `gemini-3.5-flash` is not in yet: its free tier allows 20 requests a day and a full run needs about 45. Because the evaluation caches every successful answer, running `make eval model=gemini-3.5-flash` on three consecutive days completes it without repeating any request.

Full reports with per-field accuracy and every mistake: [docs/evaluation](docs/evaluation).

The test set has 40 fictional documents made by [`tools/invoice-factory`](tools/invoice-factory): 30 regular invoices across five layouts and six countries, 4 with a deliberate arithmetic error, 3 image-only scans with tilt and noise, and 3 documents that are not invoices. Layouts differ in date formats (`03/11/2026`, `11/03/2026`, `3 November 2026`, `03.11.2026`), number formats (`£1,234.56`, `1.234,56 €`), where tax is shown and how long the invoice is (up to two pages). The ground truth is generated first and the PDF rendered from it, so every expected value is exact.

## How it works

```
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

## Running it

Requirements: [uv](https://docs.astral.sh/uv/), Docker, and a Gemini API key from Google AI Studio (the free tier is enough).

```bash
cp .env.example .env          # add GEMINI_API_KEY
make up                       # Postgres and the API in Docker, migrations included
```

Or for development, with the API on your machine:

```bash
make install
make db migrate
make run                      # http://localhost:8000/docs
```

Upload an invoice and read the result:

```bash
curl -F "file=@data/samples/001.pdf" localhost:8000/documents
curl localhost:8000/documents/<id>
curl "localhost:8000/invoices?status=needs_review"
```

| Endpoint | |
| --- | --- |
| `POST /documents` | upload a PDF up to 10 MB; `202` for a new file, `200` for one already seen |
| `GET /documents/{id}` | status, issues, token usage and the extracted invoice |
| `GET /invoices` | filter by `status` and `supplier`, cursor pagination |
| `GET /health` | database check |

From the command line:

```bash
uv run invoice-agent extract data/samples      # process a file or a folder, print a table
make samples                                   # regenerate the test set (byte-identical for a seed)
make eval                                      # evaluate the model and write a report
```

Evaluation caches model answers by file, model and prompt version, so changing the scoring never spends quota twice.

## Project layout

```
apps/api/src/invoice_agent/
  invoices/       domain models, rules, money, document service, processor, worker
  extraction/     model output schema, normalisation, LangGraph nodes and routing
  llm/            reader protocol, Gemini reader, retries, throttling, prompts
  storage/        SQLAlchemy tables, repositories, file store, pagination
  api/            FastAPI app, routes, schemas, error handling
  cli/            extract and evaluate commands
  evaluation/     ground truth, field comparison, metrics, report
apps/api/tests/   mirrors the source tree
tools/invoice-factory/   test set generator
data/samples/     40 PDFs with ground truth
docs/             specs, decisions, evaluation reports
```

## Design decisions

1. [One repository, uv workspace](docs/decisions/0001-monorepo-with-uv-workspace.md)
2. [Gemini behind a small interface](docs/decisions/0002-gemini-behind-an-interface.md)
3. [Separate models for model output and for the domain](docs/decisions/0003-separate-model-output-and-domain-models.md)
4. [A job queue in Postgres](docs/decisions/0004-postgres-backed-job-queue.md)
5. [One read per document, one repair at most](docs/decisions/0005-single-read-with-repair.md)

## Tests

```bash
make db
make check        # Ruff, Pyright in strict mode, pytest
```

192 tests. Rules, parsing and scoring are tested as pure functions; the graph runs against a fake reader; repositories, the queue and the API run against a real Postgres database, each test inside a transaction that is rolled back. Concurrency is tested for real: two workers never claim one document, two simultaneous uploads of one file create one record. No test calls Gemini.

## Limitations

- No authentication yet; the API is meant to run locally until the dashboard arrives in phase 3.
- English-language invoices in USD, EUR and GBP. Other currencies are reported as unreadable.
- Discounts shown only in the totals are not modelled; such an invoice fails the total check and goes to review.
- The tax check needs line rates. When the model misses them, a wrong tax total can pass (sample 033 in the evaluation). Checking against the single rate printed in the totals would close this gap.
- Model answers are not fully deterministic even at temperature 0, so single runs vary by a field or two.
- Files are stored on local disk behind a small interface, ready to be swapped for object storage.
- The test set is generated. It covers layout, formats and scans well, but real supplier documents are messier; the evaluation command works on any folder of PDFs with ground truth files.

## Roadmap

- **Phase 2:** read a mailbox, detect duplicate invoices, alert on price changes per supplier and product, pause the graph for human approval.
- **Phase 3:** Next.js dashboard for review and approval, authentication.
- **Phase 4:** chat over invoice data through predefined tool calls rather than free-form SQL.

All companies and people in the samples are fictional.
